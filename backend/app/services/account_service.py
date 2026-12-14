from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.cache import invalidate_public_status
from app.core.exceptions import ConflictError, DomainValidationError
from app.core.security import hash_password, verify_password
from app.database.errors import is_unique_violation
from app.models import User
from app.repositories.user_repository import UserRepository
from app.schemas.user import PasswordChange, PreferencesUpdate, ProfileUpdate, StatusPageUpdate


class AccountService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.users = UserRepository(db)

    def update_profile(self, user: User, data: ProfileUpdate) -> User:
        user.full_name = data.full_name
        self.db.commit()
        return user

    def change_password(self, user: User, data: PasswordChange) -> User:
        if not verify_password(data.current_password, user.password_hash):
            raise DomainValidationError("A senha atual está incorreta.")
        user.password_hash = hash_password(data.new_password)
        user.token_version += 1  # logs out every other session
        self.db.commit()
        return user

    def update_preferences(self, user: User, data: PreferencesUpdate) -> User:
        if data.default_timeout_seconds >= data.default_interval_seconds:
            raise DomainValidationError("O timeout padrão deve ser menor que o intervalo padrão.")
        for field, value in data.model_dump().items():
            setattr(user, field, value)
        self.db.commit()
        return user

    def update_status_page(self, user: User, data: StatusPageUpdate) -> User:
        message = "Este endereço de status page já está em uso."
        if data.status_page_slug and self.users.slug_taken(data.status_page_slug, user.id):
            raise ConflictError(message)
        old_slug = user.status_page_slug
        user.status_page_slug = data.status_page_slug
        user.status_page_title = data.status_page_title
        try:
            self.db.commit()
        except IntegrityError as exc:  # another account took the slug concurrently
            self.db.rollback()
            if is_unique_violation(exc):
                raise ConflictError(message) from exc
            raise
        # The old address must stop answering immediately, not when its cache entry expires.
        invalidate_public_status(old_slug)
        invalidate_public_status(user.status_page_slug)
        return user
