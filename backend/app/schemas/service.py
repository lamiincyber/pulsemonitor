import uuid
from datetime import datetime
from typing import Annotated

from pydantic import Field, StringConstraints, model_validator

from app.models.enums import HttpMethod, ServiceStatus
from app.schemas.common import InputModel, ORMModel

ServiceName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
Description = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]
ServiceURL = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2048)]
StatusCode = Annotated[int, Field(ge=100, le=599)]
IntervalSeconds = Annotated[int, Field(ge=30, le=86_400)]
TimeoutSeconds = Annotated[int, Field(ge=1, le=30)]


class ServiceWrite(InputModel):
    """Fields shared by create and full update (PUT)."""

    name: ServiceName
    url: ServiceURL
    description: Description | None = None
    http_method: HttpMethod = HttpMethod.GET
    expected_status_code: StatusCode | None = None
    interval_seconds: IntervalSeconds | None = None
    timeout_seconds: TimeoutSeconds | None = None
    is_active: bool = True
    is_public: bool = False

    @model_validator(mode="after")
    def timeout_below_interval(self) -> "ServiceWrite":
        if (
            self.interval_seconds is not None
            and self.timeout_seconds is not None
            and self.timeout_seconds >= self.interval_seconds
        ):
            raise ValueError("O timeout deve ser menor que o intervalo de monitoramento.")
        return self


class ServiceCreate(ServiceWrite):
    """POST: optional fields fall back to defaults (interval/timeout: the account defaults)."""


class ServiceUpdate(ServiceWrite):
    """PUT replaces the whole resource, so every field must be sent explicitly.

    Without this, omitting e.g. ``is_public`` would silently reset it to ``false``.
    ``null`` is still accepted where it is meaningful (description, expected status,
    interval/timeout = use the account defaults). Use PATCH for partial changes.
    """

    description: Description | None
    http_method: HttpMethod
    expected_status_code: StatusCode | None
    interval_seconds: IntervalSeconds | None
    timeout_seconds: TimeoutSeconds | None
    is_active: bool
    is_public: bool


class ServicePatch(InputModel):
    """PATCH: only the fields present in the body change; the rest keep their values."""

    name: ServiceName | None = None
    url: ServiceURL | None = None
    description: Description | None = None
    http_method: HttpMethod | None = None
    expected_status_code: StatusCode | None = None
    interval_seconds: IntervalSeconds | None = None
    timeout_seconds: TimeoutSeconds | None = None
    is_active: bool | None = None
    is_public: bool | None = None


class ServiceRead(ORMModel):
    id: uuid.UUID
    name: str
    url: str
    description: str | None
    http_method: HttpMethod
    expected_status_code: int | None
    interval_seconds: int
    timeout_seconds: int
    is_active: bool
    is_public: bool
    is_demo: bool
    status: ServiceStatus
    consecutive_failures: int
    last_checked_at: datetime | None
    last_status_code: int | None
    last_response_time_ms: int | None
    next_check_at: datetime | None
    created_at: datetime
    updated_at: datetime
    uptime_24h: float | None = None
