"""Demo data: created through the real monitoring rules, isolated, removable."""

from collections import Counter
from datetime import timedelta

import pytest
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.demo import seed
from app.demo.__main__ import main as demo_cli
from app.models import (
    CheckResult,
    Incident,
    MonitoredService,
    MonitoringCheck,
    Notification,
    ServiceStatus,
    User,
)
from app.services.scheduler_service import SchedulerService
from app.utils.time import utcnow

DAYS = 2  # short history keeps the tests fast; the rules are the same as for 30 days
EMAIL = "ana@example.com"


@pytest.fixture
def owner(auth, db: Session) -> User:
    return seed.find_user(db, EMAIL)


@pytest.fixture
def real_service(create_service, client, auth) -> dict:
    service = create_service(name="Example")
    client.post(f"/api/services/{service['id']}/check", headers=auth)  # one real check
    return service


def _demo_services(db: Session) -> list[MonitoredService]:
    db.expire_all()
    return list(db.scalars(select(MonitoredService).where(MonitoredService.is_demo.is_(True))))


def test_add_creates_every_situation(db: Session, owner: User):
    result = seed.add(db, owner, days=DAYS)

    assert result.services == len(seed.SCENARIOS) == 10
    assert result.by_status == {"up": 5, "degraded": 2, "down": 2, "paused": 1}
    assert result.open_incidents == 2  # exactly the two offline services
    assert result.checks > 0 and result.incidents >= 2 and result.notifications >= 2
    for service in _demo_services(db):
        assert service.is_demo and not service.is_public
        assert service.description.startswith(seed.DEMO_DESCRIPTION_PREFIX)
        assert service.url.endswith(".example/health")  # reserved TLD, never resolvable


def test_status_matches_the_stored_checks(db: Session, owner: User):
    """Status, failure counter and incidents follow the worker's rules over the checks."""
    seed.add(db, owner, days=DAYS)
    threshold = owner.failure_threshold

    for service in _demo_services(db):
        results = list(
            db.scalars(
                select(MonitoringCheck.result)
                .where(MonitoringCheck.service_id == service.id)
                .order_by(MonitoringCheck.checked_at.desc())
            )
        )
        trailing = 0
        for result in results:
            if not CheckResult(result).counts_as_downtime:
                break
            trailing += 1
        open_incidents = db.scalars(
            select(Incident).where(
                Incident.service_id == service.id, Incident.resolved_at.is_(None)
            )
        ).all()

        if service.status is ServiceStatus.PAUSED:
            assert not service.is_active and service.next_check_at is None
            assert open_incidents == []
            continue
        assert service.consecutive_failures == trailing
        if trailing == 0:
            assert service.status is ServiceStatus.UP
            assert open_incidents == []
        elif trailing < threshold:
            assert service.status is ServiceStatus.DEGRADED
            assert open_incidents == []
        else:
            assert service.status is ServiceStatus.DOWN
            assert len(open_incidents) == 1
            assert open_incidents[0].failed_checks == trailing
        last = db.scalar(
            select(MonitoringCheck)
            .where(MonitoringCheck.service_id == service.id)
            .order_by(MonitoringCheck.checked_at.desc())
            .limit(1)
        )
        assert service.last_checked_at == last.checked_at
        assert service.last_response_time_ms == last.response_time_ms


def test_dashboard_is_computed_from_demo_and_real_data(client, auth, db, owner, real_service):
    seed.add(db, owner, days=DAYS)
    body = client.get("/api/dashboard/summary?period=24h", headers=auth).json()

    assert body["total_services"] == 11  # 10 demo + the real "Example"
    assert body["online"] == 6 and body["offline"] == 2
    assert body["degraded"] == 2 and body["paused"] == 1
    assert body["active_incidents"] == 2
    names = {c["name"]: c["is_demo"] for c in body["comparison"]}
    assert names["Example"] is False and names["API de Estoque"] is True

    # average availability = mean of each service's availability over its stored checks
    since = utcnow().timestamp() - 86_400
    per_service = []
    for service in db.scalars(select(MonitoredService)):
        rows = db.scalars(
            select(MonitoringCheck.result).where(MonitoringCheck.service_id == service.id)
        ).all()
        checks = [
            CheckResult(r)
            for r, at in zip(
                rows,
                db.scalars(
                    select(MonitoringCheck.checked_at).where(
                        MonitoringCheck.service_id == service.id
                    )
                ).all(),
                strict=True,
            )
            if at.timestamp() >= since
        ]
        measured = [c for c in checks if c.is_measurable]
        if measured:
            successes = sum(c is CheckResult.SUCCESS for c in measured)
            per_service.append(successes * 100 / len(measured))
    assert body["avg_availability"] == pytest.approx(sum(per_service) / len(per_service), abs=0.01)


def test_api_exposes_the_demo_flag(client, auth, db, owner, real_service):
    seed.add(db, owner, days=DAYS)
    items = client.get("/api/services?page_size=50", headers=auth).json()["items"]
    flags = Counter(item["is_demo"] for item in items)
    assert flags == {True: 10, False: 1}


def test_demo_services_are_read_only(client, auth, db, owner):
    seed.add(db, owner, days=DAYS)
    service = next(s for s in _demo_services(db) if s.name == "API de Pagamentos")
    base = f"/api/services/{service.id}"
    full = {
        "name": "Outro nome",
        "url": "https://example.com",
        "description": None,
        "http_method": "GET",
        "expected_status_code": None,
        "interval_seconds": 300,
        "timeout_seconds": 10,
        "is_active": True,
        "is_public": True,
    }
    responses = [
        client.put(base, json=full, headers=auth),
        client.patch(base, json={"is_public": True}, headers=auth),
        client.post(f"{base}/pause", headers=auth),
        client.post(f"{base}/resume", headers=auth),
        client.post(f"{base}/check", headers=auth),
    ]
    assert [r.status_code for r in responses] == [409] * 5
    assert "demonstrativo" in responses[0].json()["error"]["message"]
    # reading still works
    assert client.get(base, headers=auth).status_code == 200
    assert client.get(f"{base}/metrics?period=7d", headers=auth).json()["total_checks"] > 0


def test_deleting_one_demo_service_removes_its_notifications(client, auth, db, owner):
    seed.add(db, owner, days=DAYS)
    service = next(s for s in _demo_services(db) if s.name == "API de Estoque")
    assert db.scalar(select(func.count()).where(Notification.service_id == service.id)) > 0

    assert client.delete(f"/api/services/{service.id}", headers=auth).status_code == 204
    db.expire_all()
    orphan = db.scalar(
        select(func.count()).where(
            Notification.user_id == owner.id, Notification.service_id.is_(None)
        )
    )
    assert orphan == 0


def test_worker_never_probes_demo_services(db: Session, owner: User, real_service):
    seed.add(db, owner, days=DAYS)
    db.execute(update(MonitoredService).values(next_check_at=None))  # everything "due"
    db.commit()
    claimed = set(SchedulerService(db).claim_due_services())
    assert claimed == {real_service_id(db)}


def real_service_id(db: Session):
    return db.scalar(select(MonitoredService.id).where(MonitoredService.is_demo.is_(False)))


def test_demo_services_never_reach_the_public_page(client, auth, db, owner):
    response = client.put(
        "/api/account/status-page", json={"status_page_slug": "ana-status"}, headers=auth
    )
    assert response.status_code == 200
    seed.add(db, owner, days=DAYS)
    db.execute(update(MonitoredService).values(is_public=True))  # even if forced
    db.commit()
    page = client.get("/api/public/status/ana-status").json()
    assert page["services"] == []


def test_remove_deletes_only_demo_data(client, auth, db, owner, real_service):
    seed.add(db, owner, days=DAYS)
    real_checks = db.scalar(
        select(func.count()).where(MonitoringCheck.service_id == real_service["id"])
    )

    removed = seed.remove(db, owner)

    assert removed.services == 10
    db.expire_all()
    assert seed.summary(db, owner).services == 0
    assert db.scalar(select(func.count()).select_from(MonitoredService)) == 1
    assert db.scalar(select(func.count()).select_from(Incident)) == 0
    assert (
        db.scalar(select(func.count()).where(MonitoringCheck.service_id == real_service["id"]))
        == real_checks
    )
    assert (
        db.scalar(
            select(func.count()).select_from(Notification).where(Notification.service_id.is_(None))
        )
        == 0
    )


def test_remove_is_scoped_to_one_account(client, register, db, owner):
    register(email="bruno@example.com")
    other = seed.find_user(db, "bruno@example.com")
    seed.add(db, owner, days=DAYS)
    seed.add(db, other, days=DAYS)

    seed.remove(db, owner)

    assert seed.summary(db, owner).services == 0
    assert seed.summary(db, other).services == 10


def test_add_refuses_twice_and_on_name_clash(db, owner, create_service):
    seed.add(db, owner, days=DAYS)
    with pytest.raises(seed.DemoDataError, match="já tem dados"):
        seed.add(db, owner, days=DAYS)

    seed.remove(db, owner)
    create_service(name="api de pagamentos")  # a REAL service with a demo name
    with pytest.raises(seed.DemoDataError, match="API de Pagamentos"):
        seed.add(db, owner, days=DAYS)
    assert seed.summary(db, owner).services == 0  # nothing was half-created


def test_threshold_one_cannot_be_degraded(db, owner):
    owner.failure_threshold = 1
    db.commit()
    result = seed.add(db, owner, days=DAYS)
    assert "degraded" not in result.by_status
    assert any("instável" in w for w in result.warnings)


def test_old_notifications_are_already_read(db, owner):
    seed.add(db, owner, days=DAYS)
    rows = db.execute(select(Notification.created_at, Notification.read_at)).all()
    assert rows
    for created_at, read_at in rows:
        if created_at < utcnow() - seed.UNREAD_WINDOW:
            assert read_at is not None


# --------------------------------------------------------------------------- CLI


def test_cli_add_status_remove(auth, monkeypatch, capsys):
    monkeypatch.setattr(seed, "HISTORY_DAYS", DAYS)
    monkeypatch.setattr(seed, "add", lambda db, owner, _add=seed.add: _add(db, owner, days=DAYS))
    assert demo_cli(["add", "--email", EMAIL]) == 0
    assert "serviços demo:        10" in capsys.readouterr().out

    monkeypatch.setattr("builtins.input", lambda _: "não")
    assert demo_cli(["remove", "--email", EMAIL]) == 1
    assert "Nada foi alterado" in capsys.readouterr().out

    assert demo_cli(["remove", "--email", EMAIL, "--yes"]) == 0
    assert demo_cli(["status", "--email", EMAIL]) == 0
    assert "serviços demo:        0" in capsys.readouterr().out


def test_cli_unknown_account(capsys):
    assert demo_cli(["status", "--email", "ninguem@example.com"]) == 2
    assert "Nenhuma conta" in capsys.readouterr().err


def test_full_history_incidents_match_the_checks(db: Session, owner: User):
    """30 days: several outages per service. Every incident covers exactly its failed checks."""
    seed.add(db, owner)  # default HISTORY_DAYS
    down = [s for s in _demo_services(db) if s.status is ServiceStatus.DOWN]
    assert seed.summary(db, owner).open_incidents == len(down) == 2

    for incident in db.scalars(select(Incident)):
        end = incident.resolved_at or utcnow()
        failed = db.scalar(
            select(func.count()).where(
                MonitoringCheck.service_id == incident.service_id,
                MonitoringCheck.checked_at >= incident.started_at,
                MonitoringCheck.checked_at < end,
                MonitoringCheck.result.in_(
                    [CheckResult.FAILURE, CheckResult.TIMEOUT, CheckResult.CONNECTION_ERROR]
                ),
            )
        )
        # opened at the threshold-th failure, with failed_checks = threshold already counted
        assert incident.failed_checks == failed + owner.failure_threshold - 1
    paused = next(s for s in _demo_services(db) if s.status is ServiceStatus.PAUSED)
    resolved_at = db.scalars(select(Incident.resolved_at).where(Incident.service_id == paused.id))
    assert all(r is not None and r < utcnow() - timedelta(days=2) for r in resolved_at)
