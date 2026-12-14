from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession
from app.schemas.monitoring import DashboardSummary, Period
from app.services.metrics_service import MetricsService

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/summary", response_model=DashboardSummary)
def dashboard_summary(user: CurrentUser, db: DbSession, period: Period = Period.DAY):
    return MetricsService(db).dashboard(user, period)
