from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession
from app.api.responses import error_responses
from app.core.security import create_access_token
from app.schemas.auth import TokenResponse
from app.schemas.user import (
    PasswordChange,
    PreferencesUpdate,
    ProfileUpdate,
    StatusPageUpdate,
    UserRead,
)
from app.services.account_service import AccountService

router = APIRouter(prefix="/account", tags=["Account"])


@router.patch("/profile", response_model=UserRead)
def update_profile(data: ProfileUpdate, user: CurrentUser, db: DbSession) -> UserRead:
    return UserRead.model_validate(AccountService(db).update_profile(user, data))


@router.post(
    "/password",
    response_model=TokenResponse,
    summary="Change password; other sessions are revoked and a fresh token is returned",
)
def change_password(data: PasswordChange, user: CurrentUser, db: DbSession) -> TokenResponse:
    user = AccountService(db).change_password(user, data)
    token, expires_in = create_access_token(user.id, user.token_version)
    return TokenResponse(
        access_token=token, expires_in=expires_in, user=UserRead.model_validate(user)
    )


@router.put("/preferences", response_model=UserRead)
def update_preferences(data: PreferencesUpdate, user: CurrentUser, db: DbSession) -> UserRead:
    return UserRead.model_validate(AccountService(db).update_preferences(user, data))


@router.put("/status-page", response_model=UserRead, responses=error_responses(409))
def update_status_page(data: StatusPageUpdate, user: CurrentUser, db: DbSession) -> UserRead:
    return UserRead.model_validate(AccountService(db).update_status_page(user, data))
