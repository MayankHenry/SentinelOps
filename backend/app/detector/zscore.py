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

WINDOW_SIZE = 12                    # baseline points used to compute rolling median/MAD
MIN_DATA_POINTS = 8                 # need at least this many baseline points before judging
Z_THRESHOLD = 3.5                   # |z-score| above this counts as a breach (raised from 3.0)
CONSECUTIVE_BREACHES_REQUIRED = 2   # must breach on this many consecutive ticks before opening an incident
DETECTOR_INTERVAL_SECONDS = 10.0

# Consistency constant so MAD approximates stdev for normally-distributed data
MAD_SCALE = 1.4826

OPEN_STATUSES = ("open", "investigating", "pending_approval")
METRIC_NAMES = list(BASELINE.keys())  # reuses whatever the generator tracks

# In-memory streak counter: (service_name, metric_name) -> consecutive breach count.
# Single-process, same caveat as telemetry/state.py — fine for a dev detector,
# would move to Redis if this ran across multiple workers.
_breach_streaks: dict[tuple[str, str], int] = {}


def _severity_for_zscore(z: float) -> str:
    """
    Deliberately coarse — z-score-to-severity banding, not a calibrated
    model. Good enough for a threshold detector; the agent (Day 5+) is
    where actual reasoning about impact happens.
    """
    abs_z = abs(z)
    if abs_z >= 10:
        return "critical"
    if abs_z >= 6:
        return "high"
    return "medium"


def _robust_baseline(values: list[float]) -> tuple[float, float]:
    """
    Median + MAD (median absolute deviation) instead of mean + stdev.

    Why: with a plain rolling mean/stdev, if the anomaly itself is still
    sitting inside the baseline window (e.g. a spike that's fading out),
    the "baseline" ends up contaminated by the very anomaly it's supposed
    to be measuring against — the mean drags toward the spike, and a
    *return to normal* can score as anomalous instead. Median and MAD are
    far more resistant to a handful of outlier points inside the window,
    so the baseline stays representative of "normal" even with some
    anomalous points mixed in.
    """
    median = statistics.median(values)
    deviations = [abs(v - median) for v in values]
    mad = statistics.median(deviations) * MAD_SCALE
    return median, mad


def _existing_open_incident(db: Session, service_name: str, metric_name: str):
    """
    Prevents incident spam: if this exact service+metric pair already
    has an incident that isn't resolved/rejected, don't open another —
    the existing one is still being investigated/awaiting approval.
    """
    return (
        db.query(Incident)
        .filter(
            Incident.service_name == service_name,
            Incident.detected_metric == metric_name,
            Incident.status.in_(OPEN_STATUSES),
        )
        .first()
    )


def _check_metric(db: Session, service_name: str, metric_name: str) -> None:
    key = (service_name, metric_name)

    rows = (
        db.query(Metric)
        .filter(Metric.service_name == service_name, Metric.metric_name == metric_name)
        .order_by(desc(Metric.created_at))
        .limit(WINDOW_SIZE + 1)
        .all()
    )

    if len(rows) < MIN_DATA_POINTS + 1:
        return  # not enough history yet to judge safely

    latest = rows[0]
    baseline_values = [r.value for r in rows[1:]]

    median, mad = _robust_baseline(baseline_values)

    if mad == 0:
        _breach_streaks[key] = 0
        return  # perfectly flat baseline window — nothing safe to divide by

    z = (latest.value - median) / mad

    if abs(z) < Z_THRESHOLD:
        _breach_streaks[key] = 0  # reset streak the moment it's back under threshold
        return

    # Breach on this tick — bump the streak and only act once it's sustained
    _breach_streaks[key] = _breach_streaks.get(key, 0) + 1

    if _breach_streaks[key] < CONSECUTIVE_BREACHES_REQUIRED:
        log.info(
            "anomaly_breach_pending_confirmation",
            service_name=service_name,
            metric_name=metric_name,
            z_score=round(z, 2),
            streak=_breach_streaks[key],
            required=CONSECUTIVE_BREACHES_REQUIRED,
        )
        return

    if _existing_open_incident(db, service_name, metric_name) is not None:
        return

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
        "incident_detected",
        incident_id=str(incident.id),
        service_name=service_name,
        metric_name=metric_name,
        z_score=round(z, 2),
        severity=severity,
        detected_value=round(latest.value, 4),
        baseline_median=round(median, 4),
        consecutive_breaches=_breach_streaks[key],
    )

    # Reset after opening — the next incident for this pair needs its own fresh streak
    _breach_streaks[key] = 0


async def detector_loop(interval_seconds: float = DETECTOR_INTERVAL_SECONDS) -> None:
    """
    Runs forever as a background task (started alongside telemetry_loop
    in main.py). Every tick, checks every (service, metric) pair against
    a rolling median/MAD z-score. An incident opens only once a pair has
    breached Z_THRESHOLD on CONSECUTIVE_BREACHES_REQUIRED ticks in a row —
    this cuts single-tick statistical false positives and, combined with
    the median/MAD baseline, avoids flagging a *return to normal* as
    anomalous right after a real spike fades out.

    No ML here on purpose: a rolling threshold is exactly the right
    amount of sophistication for this layer. The interesting reasoning
    happens in the agent (Day 5 onward), which investigates *why* the
    incident this loop just opened is happening.
    """
    log.info(
        "detector_loop_started",
        interval_seconds=interval_seconds,
        z_threshold=Z_THRESHOLD,
        window_size=WINDOW_SIZE,
        consecutive_breaches_required=CONSECUTIVE_BREACHES_REQUIRED,
    )

    while True:
        db = SessionLocal()
        try:
            for service_name in SERVICES:
                for metric_name in METRIC_NAMES:
                    _check_metric(db, service_name, metric_name)
        except Exception:
            db.rollback()
            log.exception("detector_loop_error")
        finally:
            db.close()

        await asyncio.sleep(interval_seconds)