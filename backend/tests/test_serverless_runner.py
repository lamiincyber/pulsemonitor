"""Celery-free scheduling (Vercel): /api/internal/run-due-checks and the check runner."""

import contextlib

import pytest
from sqlalchemy import func, select

from app.core.config import get_settings
from app.models import MonitoredService, MonitoringCheck
from app.services import check_runner
from app.services.monitoring_service import MonitoringService

SECRET = "cron-secret-for-tests-1234567890"
URL = "/api/internal/run-due-checks"


@pytest.fixture
def runner(monkeypatch, prober):
    state = {"available": True}

    @contextlib.contextmanager
    def fake_single_flight(key: str, ttl_seconds: int):
        yield state["available"]

    monkeypatch.setattr(check_runner, "single_flight", fake_single_flight)
    monkeypatch.setattr(
        check_runner, "MonitoringService", lambda db: MonitoringService(db, prober=prober)
    )
    return state


@pytest.fixture
def cron_secret(monkeypatch):
    monkeypatch.setattr(get_settings(), "cron_secret", SECRET)


def _checks(db) -> int:
    db.expire_all()
    return db.scalar(select(func.count()).select_from(MonitoringCheck))


def test_runs_every_due_service_once(db, create_service, transport, runner):
    transport.respond(200)
    create_service(name="one", url="https://one.example.com")
    create_service(name="two", url="https://two.example.com")
    create_service(name="paused", url="https://three.example.com", is_active=False)

    summary = check_runner.run_due_checks(max_workers=2)

    assert (summary.claimed, summary.checked, summary.failed) == (2, 2, 0)
    assert summary.results == {"success": 2}
    assert _checks(db) == 2
    again = check_runner.run_due_checks()  # next_check_at moved forward: nothing due
    assert again.claimed == 0 and _checks(db) == 2


def test_status_and_incidents_follow_the_normal_rules(db, create_service, transport, runner):
    transport.respond(503)
    service = create_service()
    for _ in range(3):  # default failure threshold
        db.execute(
            MonitoredService.__table__.update().values(next_check_at=None)
        )  # make it due again
        db.commit()
        check_runner.run_due_checks()
    db.expire_all()
    row = db.get(MonitoredService, service["id"])
    assert row.status == "down" and row.consecutive_failures == 3


def test_locked_service_is_skipped(db, create_service, transport, runner):
    runner["available"] = False
    create_service()
    summary = check_runner.run_due_checks()
    assert (summary.claimed, summary.checked, summary.skipped) == (1, 0, 1)


def test_one_broken_check_does_not_stop_the_others(monkeypatch, db, create_service, runner):
    create_service(name="one", url="https://one.example.com")
    create_service(name="two", url="https://two.example.com")
    calls = {"n": 0}

    def flaky(service_id):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("boom")
        return "success"

    monkeypatch.setattr(check_runner, "_check_one", flaky)
    summary = check_runner.run_due_checks()
    assert (summary.checked, summary.failed) == (1, 1)


def test_endpoint_is_disabled_without_cron_secret(client):
    assert client.post(URL).status_code == 404


def test_endpoint_requires_the_secret(client, cron_secret):
    assert client.post(URL).status_code == 401
    assert client.post(URL, headers={"Authorization": "Bearer wrong"}).status_code == 401
    assert client.post(URL, headers={"Authorization": SECRET}).status_code == 401


def test_endpoint_runs_checks(client, db, create_service, transport, runner, cron_secret):
    transport.respond(200)
    create_service()
    for method in ("post", "get"):  # Schedules default to POST, legacy Cron Jobs use GET
        response = getattr(client, method)(URL, headers={"Authorization": f"Bearer {SECRET}"})
        assert response.status_code == 200
    assert response.json()["claimed"] == 0  # second call: nothing due any more
    assert _checks(db) == 1


def test_endpoint_is_not_in_the_openapi_schema(client):
    assert URL not in client.get("/api/openapi.json").json()["paths"]


def test_client_ip_from_vercel_forwarded_header(client, monkeypatch, limiter):
    """On Vercel the per-IP limit uses X-Forwarded-For (overwritten by Vercel's edge)."""
    monkeypatch.setattr(get_settings(), "vercel", True)
    monkeypatch.setattr(get_settings(), "auth_rate_limit_per_minute", 2)
    body = {"email": "x@example.com", "password": "Errada123"}

    def attempt(ip: str) -> int:
        return client.post(
            "/api/auth/forgot-password",
            json={"email": body["email"]},
            headers={"X-Forwarded-For": f"{ip}, 10.0.0.1"},
        ).status_code

    assert [attempt("203.0.113.1") for _ in range(3)] == [202, 202, 429]
    assert attempt("203.0.113.2") == 202  # another client has its own bucket
