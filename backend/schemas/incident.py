from pydantic import BaseModel
import uuid
from datetime import datetime


class IncidentBase(BaseModel):
    repository: str
    branch: str
    pipeline_id: str
    severity: str = "unknown"
    status: str = "OPEN"
    retry_count: int = 0


class IncidentCreate(BaseModel):
    repository: str
    branch: str = "main"
    pipeline_id: str | None = None
    severity: str = "high"
    status: str = "OPEN"
    retry_count: int = 0


class IncidentUpdate(BaseModel):
    severity: str | None = None
    status: str | None = None
    retry_count: int | None = None


class IncidentRead(IncidentBase):
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
