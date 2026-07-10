import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.db.session import get_db

router = APIRouter(prefix="/incidents", tags=["incidents"])
log = get_logger(__name__)


@router.get("")
def list_incidents(db: Session = Depends(get_db)):
    """
    Day 1: raw SQL against the seeded table, just to prove the full
    chain (FastAPI -> SQLAlchemy -> Postgres) works end to end.
    Gets replaced with proper SQLAlchemy models + Pydantic schemas
    on Day 2 once auth/RBAC is in place.
    """
    result = db.execute(
        text(
            "SELECT id, title, severity, status, detected_metric, "
            "detected_value, baseline_value, created_at "
            "FROM incidents ORDER BY created_at DESC"
        )
    )
    rows = [dict(row._mapping) for row in result]

    log.info("incidents_listed", count=len(rows))
    return {"incidents": rows}


@router.get("/{incident_id}")
def get_incident(incident_id: uuid.UUID, db: Session = Depends(get_db)):
    result = db.execute(
        text("SELECT * FROM incidents WHERE id = :id"),
        {"id": str(incident_id)},
    )
    row = result.mappings().first()

    if row is None:
        log.warning("incident_not_found", incident_id=str(incident_id))
        raise HTTPException(status_code=404, detail="Incident not found")

    log.info("incident_fetched", incident_id=str(incident_id))
    return dict(row)
