import uuid
from datetime import timedelta

import httpx
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.models import (
    CheckResult,
    Incident,
    IncidentStatus,
    MonitoredService,
    MonitoringCheck,
    Notification,
    NotificationType,
    ServiceStatus,
)
from app.services.http_probe import HttpProber
from app.services.monitoring_service import MonitoringService
from app.services.scheduler_service import SchedulerService
from app.utils.time import utcnow


def run(db, prober, service_id, times=1, manual=False):
    monitoring = MonitoringService(db, prober=prober)
    return [monitoring.run_check(uuid.UUID(service_id), manual=manual) for _ in range(times)]


def test_successful_check_is_recorded(db, prober, transport, create_service):
    service = create_service()
    transport.respond(200)
    [check] = run(db, prober, service["id"])

    assert check.result is CheckResult.SUCCESS
    assert check.status_code == 200
    assert check.response_time_ms is not None
    stored = db.get(MonitoredService, uuid.UUID(service["id"]))
    db.refresh(stored)
    assert stored.status is ServiceStatus.UP
    assert stored.last_status_code == 200
    assert stored.last_checked_at is not None


def test_timeout_is_recorded_as_failure(db, prober, transport, create_service):
    service = create_service()
    transport.fail(httpx.ReadTimeout("slow"))
    [check] = run(db, prober, service["id"])
    assert check.result is CheckResult.TIMEOUT
    assert check.error_message
    stored = db.get(MonitoredService, uuid.UUID(service["id"]))
    assert stored.status is ServiceStatus.DEGRADED
    assert stored.consecutive_failures == 1


def test_incident_opens_after_threshold_without_duplicates(db, prober, transport, create_service):
    service = create_service()
    transport.respond(503)
    run(db, prober, service["id"], times=2)
    assert db.scalar(select(Incident)) is None  # below threshold (3)

    run(db, prober, service["id"], times=4)
    incidents = db.scalars(select(Incident)).all()
    assert len(incidents) == 1
    incident = incidents[0]
    assert incident.status is IncidentStatus.INVESTIGATING
    assert incident.failed_checks == 6
    assert incident.resolved_at is None

    stored = db.get(MonitoredService, uuid.UUID(service["id"]))
    db.refresh(stored)
    assert stored.status is ServiceStatus.DOWN

    notifications = db.scalars(select(Notification)).all()
    assert [n.type for n in notifications] == [NotificationType.SERVICE_DOWN]


def test_recovery_resolves_incident_and_notifies(db, prober, transport, create_service):
    service = create_service()
    transport.respond(500)
    run(db, prober, service["id"], times=3)
    transport.respond(200)
    run(db, prober, service["id"])

    incident = db.scalar(select(Incident))
    db.refresh(incident)
    assert incident.status is IncidentStatus.RESOLVED
    assert incident.resolved_at is not None
    assert incident.duration_seconds >= 0
    types = sorted(n.type.value for n in db.scalars(select(Notification)))
    assert types == ["service_down", "service_recovered"]

    # A new outage after recovery opens a NEW incident.
    transport.respond(500)
    run(db, prober, service["id"], times=3)
    assert len(db.scalars(select(Incident)).all()) == 2


def test_custom_failure_threshold(client: TestClient, auth, db, prober, transport, create_service):
    client.put(
        "/api/account/preferences",
        json={
            "failure_threshold": 1,
            "default_interval_seconds": 300,
            "default_timeout_seconds": 10,
            "notify_on_recovery": False,
        },
        headers=auth,
    )
    service = create_service()
    transport.respond(500)
    run(db, prober, service["id"])
    assert db.scalar(select(Incident)) is not None
    transport.respond(200)
    run(db, prober, service["id"])
    types = [n.type for n in db.scalars(select(Notification))]
    assert types == [NotificationType.SERVICE_DOWN]  # recovery notifications disabled


def test_internal_monitor_error_is_not_downtime(db, transport, create_service):
    class BrokenProber(HttpProber):
        def probe(self, *args, **kwargs):
            raise RuntimeError("bug in the monitor")

    service = create_service()
    [check] = run(db, BrokenProber(), service["id"])
    assert check.result is CheckResult.INTERNAL_ERROR
    stored = db.get(MonitoredService, uuid.UUID(service["id"]))
    db.refresh(stored)
    assert stored.status is ServiceStatus.PENDING
    assert stored.consecutive_failures == 0


def test_paused_service_is_not_checked_by_scheduler(db, prober, create_service, client, auth):
    service = create_service()
    client.post(f"/api/services/{service['id']}/pause", headers=auth)
    assert run(db, prober, service["id"]) == [None]


def test_manual_checks_on_paused_service_do_not_open_incidents(
    db, prober, transport, create_service, client, auth
):
    service = create_service()
    client.post(f"/api/services/{service['id']}/pause", headers=auth)
    transport.respond(503)
    checks = run(db, prober, service["id"], times=4, manual=True)

    # The checks are recorded (useful to test a service before resuming it)...
    assert [c.result for c in checks] == [CheckResult.FAILURE] * 4
    assert all(c.is_manual for c in checks)
    # ...but a paused service keeps its state and never opens incidents or notifies.
    stored = db.get(MonitoredService, uuid.UUID(service["id"]))
    db.refresh(stored)
    assert stored.status is ServiceStatus.PAUSED
    assert stored.consecutive_failures == 0
    assert stored.last_status_code == 503
    assert db.scalar(select(Incident)) is None
    assert db.scalar(select(Notification)) is None

    # Resuming starts a clean observation window.
    resumed = client.post(f"/api/services/{service['id']}/resume", headers=auth).json()
    assert resumed["status"] == "pending" and resumed["consecutive_failures"] == 0


def test_manual_check_endpoint(client: TestClient, auth, create_service, transport):
    service = create_service()
    transport.respond(200)
    response = client.post(f"/api/services/{service['id']}/check", headers=auth)
    assert response.status_code == 201
    assert response.json()["result"] == "success"
    assert response.json()["is_manual"] is True

    checks = client.get(f"/api/services/{service['id']}/checks", headers=auth).json()
    assert checks["total"] == 1
    assert client.get(f"/api/services/{service['id']}", headers=auth).json()["status"] == "up"


def test_manual_check_is_rate_limited(client: TestClient, auth, create_service):
    service = create_service()
    codes = [
        client.post(f"/api/services/{service['id']}/check", headers=auth).status_code
        for _ in range(7)
    ]
    assert codes[:6] == [201] * 6 and codes[6] == 429


def test_checks_filter_by_result(client: TestClient, auth, create_service, transport):
    service = create_service()
    transport.respond(200)
    client.post(f"/api/services/{service['id']}/check", headers=auth)
    transport.respond(500)
    client.post(f"/api/services/{service['id']}/check", headers=auth)
    failures = client.get(
        f"/api/services/{service['id']}/checks?result=failure", headers=auth
    ).json()
    assert failures["total"] == 1 and failures["items"][0]["status_code"] == 500


def test_scheduler_claims_each_due_service_once(db, create_service):
    due = create_service(name="due")
    create_service(name="paused", is_active=False)
    later = create_service(name="later")
    db.get(MonitoredService, uuid.UUID(later["id"])).next_check_at = utcnow() + timedelta(hours=1)
    db.commit()

    scheduler = SchedulerService(db)
    first = scheduler.claim_due_services()
    second = scheduler.claim_due_services()

    assert [str(s) for s in first] == [due["id"]]
    assert second == []  # slot already reserved: no duplicate dispatch
    service = db.get(MonitoredService, uuid.UUID(due["id"]))
    db.refresh(service)
    assert service.next_check_at > utcnow() + timedelta(seconds=50)


def test_purge_old_checks(db, create_service):
    service = create_service()
    sid = uuid.UUID(service["id"])
    db.add_all(
        [
            MonitoringCheck(
                service_id=sid, checked_at=utcnow() - timedelta(days=200), result="success"
            ),
            MonitoringCheck(service_id=sid, checked_at=utcnow(), result="success"),
        ]
    )
    db.commit()
    assert SchedulerService(db).purge_old_checks() == 1
    assert len(db.scalars(select(MonitoringCheck)).all()) == 1
