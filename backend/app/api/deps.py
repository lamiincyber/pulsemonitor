from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Query, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import AuthenticationError, RateLimitedError
from app.core.rate_limit import RateLimiter, get_rate_limiter
from app.core.security import decode_access_token
from app.database.session import get_db
from app.models import User
from app.repositories.user_repository import UserRepository

DbSession = Annotated[Session, Depends(get_db)]
bearer_scheme = HTTPBearer(auto_error=False, description="JWT obtido em /api/auth/login")


def get_current_user(
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> User:
    if credentials is None:
        raise AuthenticationError("Autenticação necessária.")
    payload = decode_access_token(credentials.credentials)
    if payload is None:
        raise AuthenticationError("Token inválido ou expirado.")
    user = UserRepository(db).get(payload.user_id)
    # A bumped token_version (password change/reset) revokes older tokens.
    if user is None or not user.is_active or user.token_version != payload.token_version:
        raise AuthenticationError("Sessão expirada. Faça login novamente.")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def client_ip(request: Request) -> str:
    if get_settings().vercel:
        forwarded = request.headers.get("x-forwarded-for", "")
        first = forwarded.split(",")[0].strip()
        if first:
            return first
    return request.client.host if request.client else "unknown"


def rate_limit(scope: str, limit_getter: Callable[[], int]) -> Callable[..., None]:
    """Dependency factory: ``Depends(rate_limit("login", lambda: 10))``."""

    def dependency(
        request: Request, limiter: Annotated[RateLimiter, Depends(get_rate_limiter)]
    ) -> None:
        if not get_settings().rate_limit_enabled:
            return
        if not limiter.hit(f"{scope}:{client_ip(request)}", limit_getter()):
            raise RateLimitedError("Muitas requisições. Aguarde um minuto e tente novamente.")

    return dependency


@dataclass(frozen=True)
class PageParams:
    page: int
    page_size: int

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


def pagination(
    page: Annotated[int, Query(ge=1, description="Página (a partir de 1)")] = 1,
    page_size: Annotated[int, Query(ge=1, le=100, description="Itens por página")] = 20,
) -> PageParams:
    return PageParams(page=page, page_size=page_size)


Pagination = Annotated[PageParams, Depends(pagination)]
