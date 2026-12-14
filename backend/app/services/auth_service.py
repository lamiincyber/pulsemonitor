from datetime import timedelta

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import AuthenticationError, ConflictError, DomainValidationError
from app.core.security import (
    create_access_token,
    generate_reset_token,
    hash_password,
    hash_reset_token,
    verify_password,
)
from app.models import PasswordResetToken, User
from app.repositories.user_repository import UserRepository
from app.schemas.auth import RegisterRequest
from app.services.email import EmailMessage, EmailSender
from app.utils.time import utcnow

# Verified when the e-mail does not exist so both paths cost the same (no user enumeration).
_DUMMY_HASH = hash_password("pulsemonitor-timing-equalizer")


class AuthService:
    def __init__(self, db: Session, email_sender: EmailSender) -> None:
        self.db = db
        self.users = UserRepository(db)
        self.email_sender = email_sender

    def register(self, data: RegisterRequest) -> User:
        email = data.email.lower()
        if self.users.get_by_email(email):
            raise ConflictError("Já existe uma conta com este e-mail.")
        user = User(
            email=email, full_name=data.full_name, password_hash=hash_password(data.password)
        )
        try:
            self.users.add(user)
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictError("Já existe uma conta com este e-mail.") from exc
        return user

    def authenticate(self, email: str, password: str) -> User:
        user = self.users.get_by_email(email)
        if user is None:
            verify_password(password, _DUMMY_HASH)
            raise AuthenticationError("E-mail ou senha incorretos.")
        if not verify_password(password, user.password_hash) or not user.is_active:
            raise AuthenticationError("E-mail ou senha incorretos.")
        return user

    @staticmethod
    def issue_token(user: User) -> tuple[str, int]:
        return create_access_token(user.id, user.token_version)

    def request_password_reset(self, email: str) -> None:
        """Always succeeds from the caller's perspective, whether or not the e-mail exists."""
        user = self.users.get_by_email(email)
        if user is None:
            return
        settings = get_settings()
        now = utcnow()
        self.users.invalidate_reset_tokens(user.id, now)
        raw_token, token_hash = generate_reset_token()
        self.users.add_reset_token(
            PasswordResetToken(
                user_id=user.id,
                token_hash=token_hash,
                created_at=now,
                expires_at=now + timedelta(minutes=settings.password_reset_token_expire_minutes),
            )
        )
        self.db.commit()
        link = f"{settings.frontend_url}/reset-password?token={raw_token}"
        self.email_sender.send(
            EmailMessage(
                to=user.email,
                subject="PulseMonitor — redefinição de senha",
                body=(
                    f"Olá, {user.full_name}.\n\nPara redefinir sua senha, acesse:\n{link}\n\n"
                    f"O link expira em {settings.password_reset_token_expire_minutes} minutos."
                ),
            )
        )

    def reset_password(self, raw_token: str, new_password: str) -> None:
        token = self.users.get_reset_token(hash_reset_token(raw_token))
        now = utcnow()
        if token is None or token.used_at is not None or token.expires_at <= now:
            raise DomainValidationError("Link de redefinição inválido ou expirado.")
        user = self.users.get(token.user_id)
        if user is None:
            raise DomainValidationError("Link de redefinição inválido ou expirado.")
        user.password_hash = hash_password(new_password)
        user.token_version += 1
        self.users.invalidate_reset_tokens(user.id, now)
        self.db.commit()
