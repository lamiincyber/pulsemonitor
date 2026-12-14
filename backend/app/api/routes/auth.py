from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.api.deps import CurrentUser, DbSession, rate_limit
from app.api.responses import error_responses
from app.core.config import get_settings
from app.core.exceptions import RateLimitedError
from app.core.rate_limit import RateLimiter, get_rate_limiter
from app.schemas.auth import (
    ForgotPasswordRequest,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
    TokenResponse,
)
from app.schemas.common import MessageResponse
from app.schemas.user import UserRead
from app.services.auth_service import AuthService
from app.services.email import EmailSender, get_email_sender

router = APIRouter(prefix="/auth", tags=["Auth"])
auth_limit = Depends(rate_limit("auth", lambda: get_settings().auth_rate_limit_per_minute))


def get_auth_service(
    db: DbSession, email_sender: Annotated[EmailSender, Depends(get_email_sender)]
) -> AuthService:
    return AuthService(db, email_sender)


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]


def _token_response(service: AuthService, user) -> TokenResponse:
    token, expires_in = service.issue_token(user)
    return TokenResponse(
        access_token=token, expires_in=expires_in, user=UserRead.model_validate(user)
    )


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[auth_limit],
    summary="Create an account and return an access token",
    responses=error_responses(409, 429),
)
def register(data: RegisterRequest, service: AuthServiceDep) -> TokenResponse:
    user = service.register(data)
    return _token_response(service, user)


@router.post(
    "/login",
    response_model=TokenResponse,
    dependencies=[auth_limit],
    responses=error_responses(401, 429),
)
def login(
    data: LoginRequest,
    service: AuthServiceDep,
    limiter: Annotated[RateLimiter, Depends(get_rate_limiter)],
) -> TokenResponse:
    # Second layer on top of the per-IP limit: attempts against ONE account are capped
    # no matter how many IPs they come from (distributed brute force / spoofed IPs).
    settings = get_settings()
    if settings.rate_limit_enabled and not limiter.hit(
        f"login-account:{data.email.lower()}", settings.auth_rate_limit_per_minute
    ):
        raise RateLimitedError("Muitas tentativas para esta conta. Aguarde um minuto.")
    user = service.authenticate(data.email, data.password)
    return _token_response(service, user)


@router.get("/me", response_model=UserRead, responses=error_responses(401))
def me(user: CurrentUser) -> UserRead:
    return UserRead.model_validate(user)


@router.post(
    "/forgot-password",
    response_model=MessageResponse,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[auth_limit],
    responses=error_responses(429),
)
def forgot_password(data: ForgotPasswordRequest, service: AuthServiceDep) -> MessageResponse:
    service.request_password_reset(data.email)
    return MessageResponse(
        message="Se o e-mail estiver cadastrado, enviaremos as instruções de redefinição."
    )


@router.post(
    "/reset-password",
    response_model=MessageResponse,
    dependencies=[auth_limit],
    responses=error_responses(429),
)
def reset_password(data: ResetPasswordRequest, service: AuthServiceDep) -> MessageResponse:
    service.reset_password(data.token, data.new_password)
    return MessageResponse(message="Senha redefinida com sucesso. Faça login novamente.")
