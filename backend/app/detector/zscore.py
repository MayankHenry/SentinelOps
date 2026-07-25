import asyncio
import statistics

from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.db.session import SessionLocal
from app.models.incident import Incident
from app.models.metric import Metric
from app.telemetry.generator import BASELINE, SERVICES

log = get_logger(__name__)

WINDOW_SIZE = 12
MIN_DATA_POINTS = 8
Z_THRESHOLD = 3.5
CONSECUTIVE_BREACHES_REQUIRED = 2
DETECTOR_INTERVAL_SECONDS = 10.0
MAD_SCALE = 1.4826

OPEN_STATUSES = ("open", "investigating", "root_cause_identified", "pending_approval", "investigation_failed")
METRIC_NAMES = list(BASELINE.keys())

_breach_streaks: dict[tuple[str, str], int] = {}

# Set by main.py at startup; called whenever this loop creates a new
# incident, so Day 5's agent can start investigating it automatically.
on_incident_created = None


def _severity_for_zscore(z: float) -> str:
    abs_z = abs(z)
    if abs_z >= 10:
        return "critical"
    if abs_z >= 6:
        return "high"
    return "medium"


def _robust_baseline(values: list[float]) -> tuple[float, float]:
    median = statistics.median(values)
    deviations = [abs(v - median) for v in values]
    mad = statistics.median(deviations) * MAD_SCALE
    return median, mad


def _existing_open_incident(db: Session, service_name: str, metric_name: str):
    return (
        db.query(Incident)
        .filter(
            Incident.service_name == service_name,
            Incident.detected_metric == metric_name,
            Incident.status.in_(OPEN_STATUSES),
        )
        .first()
    )


def _check_metric(db: Session, service_name: str, metric_name: str) -> "Incident | None":
    key = (service_name, metric_name)

    rows = (
        db.query(Metric)
        .filter(Metric.service_name == service_name, Metric.metric_name == metric_name)
        .order_by(desc(Metric.created_at))
        .limit(WINDOW_SIZE + 1)
        .all()
    )

    if len(rows) < MIN_DATA_POINTS + 1:
        return None

    latest = rows[0]
    baseline_values = [r.value for r in rows[1:]]
    median, mad = _robust_baseline(baseline_values)

    if mad == 0:
        _breach_streaks[key] = 0
        return None

    z = (latest.value - median) / mad

    if abs(z) < Z_THRESHOLD:
        _breach_streaks[key] = 0
        return None

    _breach_streaks[key] = _breach_streaks.get(key, 0) + 1

    if _breach_streaks[key] < CONSECUTIVE_BREACHES_REQUIRED:
        log.info(
            "anomaly_breach_pending_confirmation",
            service_name=service_name, metric_name=metric_name,
            z_score=round(z, 2), streak=_breach_streaks[key],
            required=CONSECUTIVE_BREACHES_REQUIRED,
        )
        return None

    if _existing_open_incident(db, service_name, metric_name) is not None:
        return None

    severity = _severity_for_zscore(z)
    incident = Incident(
        title=f"{service_name}: {metric_name} anomaly detected",
        description=(
            f"Rolling z-score detector flagged '{metric_name}' on '{service_name}' "
            f"for {_breach_streaks[key]} consecutive ticks. "
            f"Latest value {latest.value:.4f} vs baseline median {median:.4f} "
            f"(MAD {mad:.4f}) — z-score {z:.2f}."
        ),
        severity=severity,
        status="open",
        service_name=service_name,
        detected_metric=metric_name,
        detected_value=latest.value,
        baseline_value=median,
    )
    db.add(incident)
    db.commit()
    db.refresh(incident)

    log.info(
        "incident_detected", incident_id=str(incident.id), service_name=service_name,
        metric_name=metric_name, z_score=round(z, 2), severity=severity,
        detected_value=round(latest.value, 4), baseline_median=round(median, 4),
        consecutive_breaches=_breach_streaks[key],
    )
    _breach_streaks[key] = 0
    return incident


async def detector_loop(interval_seconds: float = DETECTOR_INTERVAL_SECONDS) -> None:
    log.info(
        "detector_loop_started", interval_seconds=interval_seconds,
        z_threshold=Z_THRESHOLD, window_size=WINDOW_SIZE,
        consecutive_breaches_required=CONSECUTIVE_BREACHES_REQUIRED,
    )
    while True:
        db = SessionLocal()
        new_incidents = []
        try:
            for service_name in SERVICES:
                for metric_name in METRIC_NAMES:
                    incident = _check_metric(db, service_name, metric_name)
                    if incident is not None:
                        new_incidents.append(incident)
        except Exception:
            db.rollback()
            log.exception("detector_loop_error")
        finally:
            db.close()

        # Kick off agent investigation for anything just created — outside
        # the db session above, and via the hook so this module doesn't
        # need to import the agent package directly (avoids a circular import).
        if on_incident_created is not None:
            for incident in new_incidents:
                try:
                    on_incident_created(incident)
                except Exception:
                    log.exception("on_incident_created_hook_failed", incident_id=str(incident.id))

        await asyncio.sleep(interval_seconds)
