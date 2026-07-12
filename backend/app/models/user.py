import uuid

from sqlalchemy import Column, DateTime, String, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func

from app.db.base import Base


class User(Base):
    __tablename__ = "users"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("uuid_generate_v4()"),
    )
    email = Column(String(255), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    # 'viewer' | 'on_call' — only 'on_call' can approve destructive actions (enforced Day 8)
    role = Column(String(50), nullable=False, server_default="viewer")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
