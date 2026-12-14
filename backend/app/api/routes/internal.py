import hmac
from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Header

from app.core.config import get_settings
from app.core.exceptions import AuthenticationError, NotFoundError
from app.services.check_runner import run_due_checks

router = APIRouter(prefix="/internal", tags=["Internal"], include_in_schema=False)


def _authorize(authorization: str | None) -> None:
    secret = get_settings().cron_secret
    if not secret:
        # Disabled unless CRON_SECRET is configured (the Celery setup does not need it).
        raise NotFoundError("Recurso não encontrado.")
    expected = f"Bearer {secret}"
    if not authorization or not hmac.compare_digest(authorization, expected):
        raise AuthenticationError("Não autorizado.")


@router.api_route("/run-due-checks", methods=["GET", "POST"])
def run_due_checks_endpoint(
    authorization: Annotated[str | None, Header()] = None,
) -> dict:
    """Called by a scheduler (Vercel Schedules/Cron) with ``Authorization: Bearer CRON_SECRET``.

    Runs every due check now. Hosts with a Celery worker + Beat never need this endpoint.
    """
    _authorize(authorization)
    return asdict(run_due_checks())
