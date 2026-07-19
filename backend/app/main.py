import asyncio

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import auth, health, incidents, telemetry
from app.core.logging import configure_logging, get_logger
from app.detector.zscore import detector_loop
from app.telemetry.generator import telemetry_loop

configure_logging()
log = get_logger(__name__)

app = FastAPI(
    title="SentinelOps API",
    description="AI agent for autonomous DevOps incident response.",
    version="0.1.0",
)

# Day 1: wide-open CORS for local dev against the Vite frontend.
# Tightened once auth (Day 2) and deployment (Day 14) are in place.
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
app.include_router(telemetry.router)


@app.on_event("startup")
async def on_startup():
    log.info("sentinelops_backend_starting", version=app.version)
    # Day 3: continuous fake log/metric traffic.
    app.state.telemetry_task = asyncio.create_task(telemetry_loop())
    # Day 4: rolling z-score detector watching that traffic, opening
    # Incident rows the moment something crosses threshold.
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
