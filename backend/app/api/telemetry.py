import time
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.db.session import get_db
from app.models.log_entry import LogEntry
from app.models.metric import Metric
from app.schemas.telemetry import AnomalyInjectRequest, AnomalyStatus, LogOut, MetricOut
from app.telemetry.state import anomaly_state

router = APIRouter(prefix="/telemetry", tags=["telemetry"])
log = get_logger(__name__)


@router.post("/anomalies", response_model=AnomalyStatus, status_code=201)
def inject_anomaly(payload: AnomalyInjectRequest):
    """
    Injects a synthetic anomaly pattern into the generator for a fixed
    window. Reads from /telemetry/metrics and /telemetry/logs start
    reflecting it within one generator tick (~5s). This is the on-demand
    trigger the Day 4 detector will react to.
    """
    anomaly_state.start(payload.service_name, payload.pattern, payload.duration_seconds)
    log.info(
        "anomaly_injected",
        service_name=payload.service_name,
        pattern=payload.pattern,
        duration_seconds=payload.duration_seconds,
    )
    return AnomalyStatus(
        service_name=payload.service_name,
        pattern=payload.pattern,
        expires_in_seconds=payload.duration_seconds,
    )


@router.get("/anomalies")
def list_active_anomalies():
    """Shows which services currently have an injected anomaly still running, and for how long."""
    active = anomaly_state.list_active()
    now = time.time()
    return {
        svc: {
            "pattern": entry["pattern"],
            "expires_in_seconds": max(0, int(entry["expires_at"] - now)),
        }
        for svc, entry in active.items()
    }


@router.get("/logs", response_model=list[LogOut])
def list_logs(
    service_name: Optional[str] = Query(default=None),
    level: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    db: Session = Depends(get_db),
):
    query = db.query(LogEntry)
    if service_name:
        query = query.filter(LogEntry.service_name == service_name)
    if level:
        query = query.filter(LogEntry.level == level.upper())
    return query.order_by(desc(LogEntry.created_at)).limit(limit).all()


@router.get("/metrics", response_model=list[MetricOut])
def list_metrics(
    service_name: Optional[str] = Query(default=None),
    metric_name: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=1000),
    db: Session = Depends(get_db),
):
    query = db.query(Metric)
    if service_name:
        query = query.filter(Metric.service_name == service_name)
    if metric_name:
        query = query.filter(Metric.metric_name == metric_name)
    return query.order_by(desc(Metric.created_at)).limit(limit).all()
