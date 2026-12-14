import uuid
from datetime import datetime

from sqlalchemy import select, update

from app.models import PasswordResetToken, User
from app.repositories.base import Repository


class UserRepository(Repository):
    def get(self, user_id: uuid.UUID) -> User | None:
        return self.db.get(User, user_id)

    def get_by_email(self, email: str) -> User | None:
        return self.db.scalar(select(User).where(User.email == email.lower()))

    def get_by_status_slug(self, slug: str) -> User | None:
        return self.db.scalar(select(User).where(User.status_page_slug == slug))

    def slug_taken(self, slug: str, exclude_user_id: uuid.UUID) -> bool:
        stmt = select(User.id).where(User.status_page_slug == slug, User.id != exclude_user_id)
        return self.db.scalar(stmt) is not None

    def add(self, user: User) -> User:
        self.db.add(user)
        self.db.flush()
        return user

    def add_reset_token(self, token: PasswordResetToken) -> None:
        self.db.add(token)

    def get_reset_token(self, token_hash: str) -> PasswordResetToken | None:
        return self.db.scalar(
            select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash)
        )

    def invalidate_reset_tokens(self, user_id: uuid.UUID, now: datetime) -> None:
        self.db.execute(
            update(PasswordResetToken)
            .where(PasswordResetToken.user_id == user_id, PasswordResetToken.used_at.is_(None))
            .values(used_at=now)
        )
