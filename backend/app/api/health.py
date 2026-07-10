from fastapi import APIRouter

from app.core.logging import get_logger
from app.db.session import check_db_connection

router = APIRouter(tags=["health"])
log = get_logger(__name__)


@router.get("/health")
def health_check():
    """
    Day 1 deliverable: confirms the API is up and can reach Postgres.
    Redis connectivity gets checked here too starting Day 5 once the
    Celery task queue is wired in.
    """
    db_ok = check_db_connection()
    status = "ok" if db_ok else "degraded"

    log.info("health_check", db_ok=db_ok, status=status)

    return {
        "status": status,
        "database": "connected" if db_ok else "unreachable",
        "service": "sentinelops-backend",
    }
