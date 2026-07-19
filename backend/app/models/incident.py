from sqlalchemy import Column, DateTime, Float, String, Text, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.db.base import Base


class Incident(Base):
    __tablename__ = "incidents"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("uuid_generate_v4()"),
    )
    title = Column(String(255), nullable=False)
    description = Column(Text)
    severity = Column(String(20), nullable=False, server_default="medium")
    status = Column(String(30), nullable=False, server_default="open", index=True)
    service_name = Column(String(100), index=True)
    detected_metric = Column(String(100))
    detected_value = Column(Float)
    baseline_value = Column(Float)
    root_cause_hypothesis = Column(Text)
    confidence_score = Column(Float)
    created_at = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    resolved_at = Column(DateTime(timezone=True))

    steps = relationship(
        "AgentStep", back_populates="incident", cascade="all, delete-orphan"
    )
    actions = relationship(
        "ActionTaken", back_populates="incident", cascade="all, delete-orphan"
    )
