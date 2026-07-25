import asyncio

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.agent.langgraph_loop import run_investigation_langgraph
from app.api import actions, auth, health, incidents, telemetry, ws
from app.api.ws_manager import manager
from app.core.logging import configure_logging, get_logger
from app.core.rate_limit import limiter
from app.detector import zscore as detector_module
from app.detector.zscore import detector_loop
from app.telemetry.generator import telemetry_loop

configure_logging()
log = get_logger(__name__)

app = FastAPI(title="SentinelOps API", description="AI agent for autonomous DevOps incident response.", version="0.1.0")

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(auth.router)
app.include_router(incidents.router)
app.include_router(actions.router)
app.include_router(telemetry.router)
app.include_router(ws.router)


def _trigger_investigation(incident) -> None:
    """
    Called synchronously from the detector loop the moment it creates
    an incident. Broadcasts it to any connected dashboard immediately,
    then kicks off the agent's investigation on a background thread
    (it blocks on LLM calls, so it can't run directly on the event loop).
    """
    log.info("auto_investigation_triggered", incident_id=str(incident.id))

    manager.broadcast_threadsafe({
        "type": "incident_created",
        "incident": {
            "id": str(incident.id),
            "title": incident.title,
            "service_name": incident.service_name,
            "severity": incident.severity,
            "status": incident.status,
            "detected_metric": incident.detected_metric,
            "detected_value": incident.detected_value,
            "baseline_value": incident.baseline_value,
            "created_at": incident.created_at.isoformat(),
        },
    })

    asyncio.create_task(asyncio.to_thread(run_investigation_langgraph, incident.id))


@app.on_event("startup")
async def on_startup():
    log.info("sentinelops_backend_starting", version=app.version)
    # Day 10: register the running event loop so the agent's background
    # thread can schedule broadcasts back onto it (see ws_manager.py).
    manager.loop = asyncio.get_running_loop()

    detector_module.on_incident_created = _trigger_investigation

    app.state.telemetry_task = asyncio.create_task(telemetry_loop())
    app.state.detector_task = asyncio.create_task(detector_loop())


@app.on_event("shutdown")
async def on_shutdown():
    log.info("sentinelops_backend_shutting_down")
    for task_name in ("telemetry_task", "detector_task"):
        task = getattr(app.state, task_name, None)
        if task is not None:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
