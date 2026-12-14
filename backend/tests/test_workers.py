"""Celery tasks, executed in-process (no broker needed)."""

import contextlib
import uuid

import pytest
from sqlalchemy import select

from app.models import MonitoringCheck
from app.services.monitoring_service import MonitoringService
from app.utils.formatting import format_duration
from app.workers import tasks


@pytest.fixture
def lock_state(monkeypatch):
    state = {"available": True}

    @contextlib.contextmanager
    def fake_single_flight(key: str, ttl_seconds: int):
        yield state["available"]

    monkeypatch.setattr(tasks, "single_flight", fake_single_flight)
    return state


@pytest.fixture
def task_prober(monkeypatch, prober):
    monkeypatch.setattr(tasks, "MonitoringService", lambda db: MonitoringService(db, prober=prober))


def test_dispatch_enqueues_each_due_service_once(monkeypatch, create_service):
    enqueued: list[str] = []
    monkeypatch.setattr(tasks.run_service_check, "delay", enqueued.append)
    first = create_service(name="one", url="https://one.example.com")
    second = create_service(name="two", url="https://two.example.com")
    create_service(name="paused", url="https://three.example.com", is_active=False)

    assert tasks.dispatch_due_checks() == 2
    assert sorted(enqueued) == sorted([first["id"], second["id"]])
    assert tasks.dispatch_due_checks() == 0  # already reserved for this interval


def test_run_service_check_records_result(db, create_service, transport, lock_state, task_prober):
    service = create_service()
    transport.respond(200)
    assert tasks.run_service_check(service["id"]) == "success"
    assert len(db.scalars(select(MonitoringCheck)).all()) == 1


def test_run_service_check_skips_when_locked(db, create_service, lock_state, task_prober):
    service = create_service()
    lock_state["available"] = False
    assert tasks.run_service_check(service["id"]) is None
    assert db.scalars(select(MonitoringCheck)).all() == []


def test_run_service_check_ignores_missing_or_paused(client, auth, create_service, lock_state):
    assert tasks.run_service_check(str(uuid.uuid4())) is None
    service = create_service()
    client.post(f"/api/services/{service['id']}/pause", headers=auth)
    assert tasks.run_service_check(service["id"]) is None


@pytest.mark.parametrize(
    ("seconds", "expected"),
    [(42, "42s"), (60, "1min"), (3_900, "1h 05min"), (90_000, "1d 1h")],
)
def test_format_duration(seconds: int, expected: str):
    assert format_duration(seconds) == expected
