"""
The human-in-the-loop approval gate. propose_action (Day 7's agent
tool) only ever creates a 'pending_approval' row — nothing destructive
runs until an 'on_call' user hits one of these two endpoints.

Execution itself is mocked (this is a portfolio project, not a real
Kubernetes cluster) — approving writes a plausible result string and
resolves the incident, which is enough to demonstrate the full
approval-gated pipeline end to end.
"""
import random
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import get_current_user, require_role
from app.api.ws_manager import manager
from app.core.logging import get_logger
from app.db.session import SessionLocal
from app.models.action_taken import ActionTaken
from app.models.incident import Incident
from app.models.user import User
from app.schemas.action import ActionOut

router = APIRouter(prefix="/incidents", tags=["actions"])
log = get_logger(__name__)

MOCK_EXECUTION_RESULTS = {
    "restart_pod": "Pod restarted successfully. Health checks passing.",
    "rollback_deploy": "Rolled back to previous stable version. Error rate returning to baseline.",
    "scale_up": "Scaled service to additional replicas. Load distributing normally.",
}


@router.get("/{incident_id}/actions", response_model=list[ActionOut])
def list_actions(incident_id: uuid.UUID, current_user: User = Depends(get_current_user)):
    db = SessionLocal()
    try:
        return (
            db.query(ActionTaken)
            .filter(ActionTaken.incident_id == incident_id)
            .order_by(ActionTaken.created_at.desc())
            .all()
        )
    finally:
        db.close()


@router.post("/{incident_id}/actions/{action_id}/approve", response_model=ActionOut)
async def approve_action(
    incident_id: uuid.UUID,
    action_id: uuid.UUID,
    current_user: User = Depends(require_role("on_call")),
):
    """on_call-only. Approves and (mock-)executes the proposed remediation, resolving the incident."""
    db = SessionLocal()
    try:
        action = (
            db.query(ActionTaken)
            .filter(ActionTaken.id == action_id, ActionTaken.incident_id == incident_id)
            .first()
        )
        if action is None:
            raise HTTPException(status_code=404, detail="Action not found")
        if action.status != "pending_approval":
            raise HTTPException(status_code=400, detail=f"Action is already '{action.status}', not pending approval")

        action.status = "executed"
        action.approved_by = current_user.id
        action.approved_at = datetime.now(timezone.utc)
        action.result = MOCK_EXECUTION_RESULTS.get(action.action_type, "Action executed successfully.")

        incident = db.query(Incident).filter(Incident.id == incident_id).first()
        if incident is not None:
            incident.status = "resolved"
            incident.resolved_at = datetime.now(timezone.utc)

        db.commit()
        db.refresh(action)

        log.info(
            "action_approved_and_executed", incident_id=str(incident_id),
            action_id=str(action_id), approved_by=str(current_user.id), action_type=action.action_type,
        )

        if incident is not None:
            await manager.broadcast({
                "type": "incident_updated",
                "incident": {
                    "id": str(incident.id), "title": incident.title, "service_name": incident.service_name,
                    "severity": incident.severity, "status": incident.status,
                    "detected_metric": incident.detected_metric, "detected_value": incident.detected_value,
                    "baseline_value": incident.baseline_value, "root_cause_hypothesis": incident.root_cause_hypothesis,
                    "confidence_score": incident.confidence_score, "created_at": incident.created_at.isoformat(),
                },
            })

        return action
    finally:
        db.close()


@router.post("/{incident_id}/actions/{action_id}/reject", response_model=ActionOut)
async def reject_action(
    incident_id: uuid.UUID,
    action_id: uuid.UUID,
    current_user: User = Depends(require_role("on_call")),
):
    """on_call-only. Rejects the proposed remediation without executing it."""
    db = SessionLocal()
    try:
        action = (
            db.query(ActionTaken)
            .filter(ActionTaken.id == action_id, ActionTaken.incident_id == incident_id)
            .first()
        )
        if action is None:
            raise HTTPException(status_code=404, detail="Action not found")
        if action.status != "pending_approval":
            raise HTTPException(status_code=400, detail=f"Action is already '{action.status}', not pending approval")

        action.status = "rejected"
        action.approved_by = current_user.id
        action.approved_at = datetime.now(timezone.utc)

        incident = db.query(Incident).filter(Incident.id == incident_id).first()
        if incident is not None:
            incident.status = "rejected"

        db.commit()
        db.refresh(action)

        log.info(
            "action_rejected", incident_id=str(incident_id),
            action_id=str(action_id), rejected_by=str(current_user.id),
        )

        if incident is not None:
            await manager.broadcast({
                "type": "incident_updated",
                "incident": {
                    "id": str(incident.id), "title": incident.title, "service_name": incident.service_name,
                    "severity": incident.severity, "status": incident.status,
                    "detected_metric": incident.detected_metric, "detected_value": incident.detected_value,
                    "baseline_value": incident.baseline_value, "root_cause_hypothesis": incident.root_cause_hypothesis,
                    "confidence_score": incident.confidence_score, "created_at": incident.created_at.isoformat(),
                },
            })

        return action
    finally:
        db.close()
