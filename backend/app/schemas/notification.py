import uuid
from datetime import datetime

from pydantic import BaseModel

from app.models.enums import NotificationType
from app.schemas.common import ORMModel


class NotificationRead(ORMModel):
    id: uuid.UUID
    type: NotificationType
    title: str
    message: str
    service_id: uuid.UUID | None
    incident_id: uuid.UUID | None
    read_at: datetime | None
    created_at: datetime


class UnreadCount(BaseModel):
    unread: int
