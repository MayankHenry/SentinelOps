from sqlalchemy import Column, DateTime, Float, String, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func

from app.db.base import Base


class Metric(Base):
    __tablename__ = "metrics"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("uuid_generate_v4()"),
    )
    service_name = Column(String(100), nullable=False, index=True)
    # 'error_rate' | 'latency_p99_ms' | 'request_count'
    metric_name = Column(String(100), nullable=False, index=True)
    value = Column(Float, nullable=False)
    created_at = Column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
