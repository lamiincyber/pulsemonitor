from typing import Annotated

from fastapi import APIRouter, Depends, Path, Response

from app.api.deps import DbSession, rate_limit
from app.api.responses import error_responses
from app.core.cache import Cache, get_cache, public_status_key
from app.core.config import get_settings
from app.schemas.public import PublicStatusPage
from app.services.public_status_service import PublicStatusService

router = APIRouter(prefix="/public", tags=["Public status"])
public_limit = Depends(rate_limit("public", lambda: get_settings().public_rate_limit_per_minute))


@router.get(
    "/status/{slug}",
    response_model=PublicStatusPage,
    summary="Public status page (no login; cached for a few seconds and rate limited per IP)",
    dependencies=[public_limit],
    responses=error_responses(404, 429),
)
def public_status(
    slug: Annotated[str, Path(min_length=3, max_length=60, pattern=r"^[a-zA-Z0-9-]+$")],
    db: DbSession,
    cache: Annotated[Cache, Depends(get_cache)],
) -> Response:
    ttl = get_settings().public_status_cache_seconds
    headers = {"Cache-Control": f"public, max-age={ttl}"}
    key = public_status_key(slug)
    if (cached := cache.get(key)) is not None:
        return Response(cached, media_type="application/json", headers=headers)
    body = PublicStatusService(db).get_page(slug).model_dump_json()
    cache.set(key, body, ttl)
    return Response(body, media_type="application/json", headers=headers)
