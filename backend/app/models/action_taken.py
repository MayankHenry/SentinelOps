from sqlalchemy import Column, DateTime, ForeignKey, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.db.base import Base


class ActionTaken(Base):
    __tablename__ = "actions_taken"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("uuid_generate_v4()"),
    )
    incident_id = Column(
        UUID(as_uuid=True),
        ForeignKey("incidents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # 'restart_pod' | 'rollback_deploy' | 'scale_up'
    action_type = Column(String(50), nullable=False)
    action_params = Column(JSONB)
    proposed_by = Column(String(50), nullable=False, server_default="agent")
    # 'pending_approval' | 'approved' | 'rejected' | 'executed' | 'execution_failed'
    status = Column(String(30), nullable=False, server_default="pending_approval", index=True)
    approved_by = Column(UUID(as_uuid=True), ForeignKey("users.id"))
    approved_at = Column(DateTime(timezone=True))
    result = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    incident = relationship("Incident", back_populates="actions")
