from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.db.base import Base


class AgentStep(Base):
    __tablename__ = "agent_steps"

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
    step_number = Column(Integer, nullable=False)
    # 'query_logs' | 'get_recent_deploys' | 'get_metric_history' |
    # 'search_past_incidents' | 'propose_action'
    tool_name = Column(String(100), nullable=False)
    tool_input = Column(JSONB)
    tool_output = Column(JSONB)
    reasoning = Column(Text)
    status = Column(String(20), nullable=False, server_default="success")
    error_message = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    incident = relationship("Incident", back_populates="steps")
