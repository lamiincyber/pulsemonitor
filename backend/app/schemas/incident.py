import uuid
from datetime import datetime
from typing import Literal

from app.models.enums import IncidentStatus
from app.schemas.common import InputModel, ORMModel


class IncidentRead(ORMModel):
    id: uuid.UUID
    service_id: uuid.UUID
    service_name: str
    status: IncidentStatus
    title: str
    cause: str | None
    started_at: datetime
    resolved_at: datetime | None
    duration_seconds: int
    failed_checks: int


class IncidentStatusUpdate(InputModel):
    status: Literal[IncidentStatus.IDENTIFIED, IncidentStatus.RESOLVED]
