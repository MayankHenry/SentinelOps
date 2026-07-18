import asyncio
import random

from faker import Faker
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.db.session import SessionLocal
from app.models.log_entry import LogEntry
from app.models.metric import Metric
from app.telemetry.state import anomaly_state

log = get_logger(__name__)
fake = Faker()

SERVICES = ["checkout-service", "payment-service", "auth-service"]

# Normal operating ranges — sampled every generator tick per service
BASELINE = {
    "error_rate": {"mean": 0.02, "stdev": 0.005},
    "latency_p99_ms": {"mean": 120.0, "stdev": 15.0},
    "request_count": {"mean": 500.0, "stdev": 40.0},
}

# What each injectable pattern overrides on top of baseline.
# Metrics not listed here keep sampling from BASELINE as normal —
# e.g. error_spike doesn't touch latency or request volume.
ANOMALY_PROFILES = {
    "error_spike": {
        "error_rate": {"mean": 0.20, "stdev": 0.03},
    },
    "latency_spike": {
        "latency_p99_ms": {"mean": 1200.0, "stdev": 150.0},
    },
    "service_down": {
        "error_rate": {"mean": 0.85, "stdev": 0.05},
        "latency_p99_ms": {"mean": 5000.0, "stdev": 500.0},
        "request_count": {"mean": 5.0, "stdev": 3.0},
    },
}

ERROR_MESSAGES = [
    "Connection refused to downstream dependency",
    "Timeout waiting for upstream response",
    "NullPointerException in payment handler",
    "Database connection pool exhausted",
    "5xx response from internal API gateway",
]


def _sample(profile: dict) -> float:
    """Gaussian sample around a profile's mean/stdev, clamped at zero."""
    return max(random.gauss(profile["mean"], profile["stdev"]), 0.0)


def _active_overrides(service_name: str) -> dict:
    """Returns the anomaly profile overrides currently active for this service, or {} if none."""
    active = anomaly_state.get_active(service_name)
    if active is None:
        return {}
    return ANOMALY_PROFILES.get(active["pattern"], {})


def _generate_metrics_for_service(db: Session, service_name: str) -> None:
    overrides = _active_overrides(service_name)
    for metric_name, baseline_profile in BASELINE.items():
        profile = overrides.get(metric_name, baseline_profile)
        value = _sample(profile)
        db.add(Metric(service_name=service_name, metric_name=metric_name, value=value))


def _generate_logs_for_service(db: Session, service_name: str) -> None:
    is_anomalous = anomaly_state.get_active(service_name) is not None

    if is_anomalous:
        level = random.choices(["INFO", "WARN", "ERROR"], weights=[10, 25, 65], k=1)[0]
    else:
        level = random.choices(["INFO", "WARN", "ERROR"], weights=[92, 6, 2], k=1)[0]

    if level == "ERROR":
        message = random.choice(ERROR_MESSAGES)
    elif level == "WARN":
        message = f"Elevated latency observed: {fake.sentence(nb_words=6)}"
    else:
        message = fake.sentence(nb_words=8)

    db.add(LogEntry(service_name=service_name, level=level, message=message))


async def telemetry_loop(interval_seconds: float = 5.0) -> None:
    """
    Runs forever as an asyncio background task (started on FastAPI
    startup, cancelled on shutdown — see main.py). Every tick, writes
    one metrics row per metric type and 1-3 log lines, per service.

    Whichever service has an active injected anomaly (via
    POST /telemetry/anomalies) gets sampled from that anomaly's profile
    instead of baseline for the duration of the injection window.
    """
    log.info("telemetry_loop_started", interval_seconds=interval_seconds, services=SERVICES)

    while True:
        db = SessionLocal()
        try:
            for service_name in SERVICES:
                _generate_metrics_for_service(db, service_name)
                for _ in range(random.randint(1, 3)):
                    _generate_logs_for_service(db, service_name)
            db.commit()
        except Exception:
            db.rollback()
            log.exception("telemetry_loop_error")
        finally:
            db.close()

        anomaly_state.expire_stale()
        await asyncio.sleep(interval_seconds)
