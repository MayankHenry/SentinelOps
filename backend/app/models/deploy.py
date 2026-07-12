from sqlalchemy import Column, DateTime, String, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func

from app.db.base import Base


class Deploy(Base):
    __tablename__ = "deploys"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("uuid_generate_v4()"),
    )
    service_name = Column(String(100), nullable=False, index=True)
    version = Column(String(50), nullable=False)
    deployed_by = Column(String(100))
    deployed_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    commit_sha = Column(String(40))
