import uuid
from datetime import timedelta

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.repositories.check_repository import CheckRepository
from app.repositories.service_repository import ServiceRepository
from app.utils.time import utcnow


class SchedulerService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.services = ServiceRepository(db)

    def claim_due_services(self) -> list[uuid.UUID]:
        """Select due services and push their ``next_check_at`` forward atomically.

        Because the slot is reserved in the same transaction that locked the rows,
        a service can be dispatched at most once per interval, even with several
        scheduler processes or a slow worker queue.
        """
        now = utcnow()
        due = self.services.claim_due(now, get_settings().scheduler_batch_size)
        for service in due:
            service.next_check_at = now + timedelta(seconds=service.interval_seconds)
        self.db.commit()
        return [service.id for service in due]

    def purge_old_checks(self) -> int:
        cutoff = utcnow() - timedelta(days=get_settings().check_retention_days)
        deleted = CheckRepository(self.db).delete_older_than(cutoff)
        self.db.commit()
        return deleted
