import uuid
from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, EmailStr, Field


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    # Open for Day 2 dev/demo purposes. In a real deployment you'd gate
    # 'on_call' behind an invite/admin-assigned flow, not self-signup.
    role: Optional[Literal["viewer", "on_call"]] = "viewer"


class UserOut(BaseModel):
    id: uuid.UUID
    email: EmailStr
    role: str
    created_at: datetime

    class Config:
        from_attributes = True
