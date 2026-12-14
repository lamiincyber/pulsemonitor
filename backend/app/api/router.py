from fastapi import APIRouter

from app.api.responses import error_responses
from app.api.routes import (
    account,
    auth,
    dashboard,
    health,
    incidents,
    internal,
    notifications,
    public,
    services,
)

api_router = APIRouter()
for module in (health, auth, public, internal):
    api_router.include_router(module.router)
# Every route of these routers requires a valid token.
for module in (account, dashboard, services, incidents, notifications):
    api_router.include_router(module.router, responses=error_responses(401))
