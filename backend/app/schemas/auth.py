from pydantic import BaseModel, EmailStr, Field

from app.schemas.common import InputModel
from app.schemas.user import FullName, Password, UserRead


class RegisterRequest(InputModel):
    email: EmailStr
    full_name: FullName
    password: Password


class LoginRequest(InputModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105
    expires_in: int
    user: UserRead


class ForgotPasswordRequest(InputModel):
    email: EmailStr


class ResetPasswordRequest(InputModel):
    token: str = Field(min_length=20, max_length=200)
    new_password: Password
