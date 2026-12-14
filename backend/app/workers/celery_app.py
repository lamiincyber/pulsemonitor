"""Celery application.

* ``celery -A app.workers.celery_app worker`` executes the checks.
* ``celery -A app.workers.celery_app beat`` only emits a "dispatch" tick every
  few seconds; it never talks to the monitored URLs itself.
"""

from celery import Celery

from app.core.config import get_settings
from app.core.logging import configure_logging

configure_logging()

settings = get_settings()

celery_app = Celery("pulsemonitor", broker=settings.redis_url, backend=None)
celery_app.conf.update(
    include=["app.workers.tasks"],
    task_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_ignore_result=True,
    task_acks_late=True,  # a worker crash re-queues the task instead of losing it
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=4,
    broker_connection_retry_on_startup=True,
    task_routes={
        "app.workers.tasks.dispatch_due_checks": {"queue": "scheduler"},
        "app.workers.tasks.purge_old_checks": {"queue": "scheduler"},
        "app.workers.tasks.run_service_check": {"queue": "checks"},
    },
    beat_schedule={
        "dispatch-due-checks": {
            "task": "app.workers.tasks.dispatch_due_checks",
            "schedule": float(settings.scheduler_tick_seconds),
            "options": {"expires": settings.scheduler_tick_seconds},
        },
        "purge-old-checks": {
            "task": "app.workers.tasks.purge_old_checks",
            "schedule": 6 * 3600.0,
        },
    },
)
