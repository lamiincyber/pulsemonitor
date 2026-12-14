from datetime import timedelta

from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models import Incident, ServiceStatus
from app.repositories.check_repository import CheckRepository
from app.repositories.incident_repository import IncidentRepository
from app.repositories.service_repository import ServiceRepository
from app.repositories.user_repository import UserRepository
from app.schemas.public import (
    DailyUptime,
    OverallStatus,
    PublicIncident,
    PublicService,
    PublicStatusPage,
)
from app.services.metrics_service import MetricsService
from app.utils.time import utcnow

HISTORY_DAYS = 30


class PublicStatusService:
    def __init__(self, db: Session) -> None:
        self.users = UserRepository(db)
        self.services = ServiceRepository(db)
        self.checks = CheckRepository(db)
        self.incidents = IncidentRepository(db)
        self.metrics = MetricsService(db)

    def get_page(self, slug: str) -> PublicStatusPage:
        owner = self.users.get_by_status_slug(slug.lower())
        if owner is None:
            raise NotFoundError("Status page não encontrada.")

        now = utcnow()
        since = now - timedelta(days=HISTORY_DAYS)
        services = self.services.list_public(owner.id)
        service_ids = [s.id for s in services]
        uptime = self.checks.aggregate_per_service(service_ids, since)
        # One grouped query for every service's 30-day history (was one query per service).
        daily_by_service = self.metrics.daily_availability(service_ids, HISTORY_DAYS)
        today = now.date()

        public_services = []
        for service in services:
            daily = {
                bucket.date(): value
                for bucket, value in daily_by_service.get(service.id, {}).items()
            }
            history = [
                DailyUptime(day=day, availability=daily.get(day))
                for day in (
                    today - timedelta(days=offset) for offset in range(HISTORY_DAYS - 1, -1, -1)
                )
            ]
            aggregate = uptime.get(service.id)
            public_services.append(
                PublicService(
                    name=service.name,
                    description=service.description,
                    status=service.status,
                    uptime_30d=aggregate.availability if aggregate else None,
                    last_checked_at=service.last_checked_at,
                    history=history,
                )
            )

        incidents = self.incidents.list_public([s.id for s in services], since)
        return PublicStatusPage(
            title=owner.status_page_title or "Status dos serviços",
            overall_status=_overall_status([s.status for s in services]),
            generated_at=now,
            services=public_services,
            active_incidents=[_public_incident(i) for i in incidents if i.is_open],
            recent_incidents=[_public_incident(i) for i in incidents if not i.is_open],
        )


def _public_incident(incident: Incident) -> PublicIncident:
    return PublicIncident(
        service_name=incident.service.name,
        title=incident.title,
        status=incident.status,
        started_at=incident.started_at,
        resolved_at=incident.resolved_at,
    )


def _overall_status(statuses: list[ServiceStatus]) -> OverallStatus:
    observed = [
        s for s in statuses if s in {ServiceStatus.UP, ServiceStatus.DEGRADED, ServiceStatus.DOWN}
    ]
    if not observed:
        return "unknown"
    if ServiceStatus.DOWN in observed:
        return "outage"
    if ServiceStatus.DEGRADED in observed:
        return "degraded"
    return "operational"
