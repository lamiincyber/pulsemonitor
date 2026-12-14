import re
import uuid
from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, BeforeValidator, EmailStr, Field, StringConstraints

from app.schemas.common import InputModel, ORMModel

PASSWORD_RULE = re.compile(r"^(?=.*[A-Za-z])(?=.*\d).{8,128}$")


def _check_password_strength(value: str) -> str:
    if not PASSWORD_RULE.match(value):
        raise ValueError("A senha deve ter de 8 a 128 caracteres, com letras e números.")
    return value


Password = Annotated[str, AfterValidator(_check_password_strength)]
FullName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
Slug = Annotated[
    str,
    BeforeValidator(lambda v: v.strip().lower() if isinstance(v, str) else v),
    StringConstraints(min_length=3, max_length=60, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$"),
]


class UserRead(ORMModel):
    id: uuid.UUID
    email: EmailStr
    full_name: str
    created_at: datetime
    failure_threshold: int
    default_interval_seconds: int
    default_timeout_seconds: int
    notify_on_recovery: bool
    status_page_slug: str | None
    status_page_title: str | None


class ProfileUpdate(InputModel):
    full_name: FullName


class PasswordChange(InputModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: Password


class PreferencesUpdate(InputModel):
    failure_threshold: int = Field(ge=1, le=10)
    default_interval_seconds: int = Field(ge=30, le=86_400)
    default_timeout_seconds: int = Field(ge=1, le=30)
    notify_on_recovery: bool


class StatusPageUpdate(InputModel):
    status_page_slug: Slug | None = None
    status_page_title: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
        | None
    ) = None
