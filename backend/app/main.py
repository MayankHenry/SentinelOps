import asyncio

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import auth, health, incidents, telemetry
from app.core.logging import configure_logging, get_logger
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
    # Day 3: continuous fake log/metric traffic starts alongside the API
    # itself — no separate process to remember to run. Injected anomalies
    # (POST /telemetry/anomalies) are what the Day 4 detector reacts to.
    app.state.telemetry_task = asyncio.create_task(telemetry_loop())


@app.on_event("shutdown")
async def on_shutdown():
    log.info("sentinelops_backend_shutting_down")
    task = getattr(app.state, "telemetry_task", None)
    if task is not None:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
