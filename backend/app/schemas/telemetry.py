import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class AnomalyInjectRequest(BaseModel):
    service_name: Literal["checkout-service", "payment-service", "auth-service"]
    pattern: Literal["error_spike", "latency_spike", "service_down"]
    duration_seconds: int = Field(default=120, ge=10, le=1800)


class AnomalyStatus(BaseModel):
    service_name: str
    pattern: str
    expires_in_seconds: int


class LogOut(BaseModel):
    id: uuid.UUID
    service_name: str
    level: str
    message: str
    created_at: datetime

    class Config:
        from_attributes = True


class MetricOut(BaseModel):
    id: uuid.UUID
    service_name: str
    metric_name: str
    value: float
    created_at: datetime

    class Config:
        from_attributes = True
