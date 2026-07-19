import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.db.session import get_db
from app.models.incident import Incident

router = APIRouter(prefix="/incidents", tags=["incidents"])
log = get_logger(__name__)


def _serialize(incident: Incident) -> dict:
    return {
        "id": str(incident.id),
        "title": incident.title,
        "description": incident.description,
        "service_name": incident.service_name,
        "severity": incident.severity,
        "status": incident.status,
        "detected_metric": incident.detected_metric,
        "detected_value": incident.detected_value,
        "baseline_value": incident.baseline_value,
        "root_cause_hypothesis": incident.root_cause_hypothesis,
        "confidence_score": incident.confidence_score,
        "created_at": incident.created_at.isoformat(),
        "resolved_at": incident.resolved_at.isoformat() if incident.resolved_at else None,
    }


@router.get("")
def list_incidents(
    status: Optional[str] = Query(default=None),
    service_name: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    db: Session = Depends(get_db),
):
    """
    Day 1: raw SQL against a seeded row, just to prove the chain worked.
    Day 4: real ORM query against Incident rows the detector actually
    creates, with filters for the two things you'll want most —
    which service, and which status.
    """
    query = db.query(Incident)
    if status:
        query = query.filter(Incident.status == status)
    if service_name:
        query = query.filter(Incident.service_name == service_name)

    rows = query.order_by(desc(Incident.created_at)).limit(limit).all()
    log.info("incidents_listed", count=len(rows))

    return {"incidents": [_serialize(row) for row in rows]}


@router.get("/{incident_id}")
def get_incident(incident_id: uuid.UUID, db: Session = Depends(get_db)):
    incident = db.query(Incident).filter(Incident.id == incident_id).first()

    if incident is None:
        log.warning("incident_not_found", incident_id=str(incident_id))
        raise HTTPException(status_code=404, detail="Incident not found")

    log.info("incident_fetched", incident_id=str(incident_id))
    return _serialize(incident)
