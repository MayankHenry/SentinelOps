import logging
import sys

import structlog

from app.core.config import settings


def configure_logging() -> None:
    """
    Configure structlog to emit JSON logs in production-like environments
    and pretty console output in local dev. Called once at app startup.

    Every log call anywhere in the app should use:
        from app.core.logging import get_logger
        log = get_logger(__name__)
        log.info("incident_detected", incident_id=str(incident.id), metric="error_rate")

    Structured key-value fields (not string-formatted messages) are the point —
    this is what makes agent_steps and incident logs greppable/queryable later,
    and it's what OpenTelemetry tracing (Day 12) hooks into cleanly.
    """
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=settings.log_level,
    )

    shared_processors = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
    ]

    if settings.environment == "development":
        renderer = structlog.dev.ConsoleRenderer()
    else:
        renderer = structlog.processors.JSONRenderer()

    structlog.configure(
        processors=shared_processors + [renderer],
        wrapper_class=structlog.make_filtering_bound_logger(
            logging.getLevelName(settings.log_level)
        ),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str = __name__):
    return structlog.get_logger(name)
