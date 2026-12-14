import uuid
from datetime import timedelta

from fastapi.testclient import TestClient

from app.models import MonitoringCheck
from app.utils.time import utcnow


def seed_checks(db, service_id: str, specs: list[tuple[str, int | None, timedelta]]):
    sid = uuid.UUID(service_id)
    now = utcnow()
    db.add_all(
        MonitoringCheck(service_id=sid, result=result, response_time_ms=ms, checked_at=now - age)
        for result, ms, age in specs
    )
    db.commit()


def test_service_metrics(client: TestClient, auth, db, create_service):
    service = create_service()
    minute = timedelta(minutes=1)
    seed_checks(
        db,
        service["id"],
        [
            ("success", 100, minute),
            ("success", 200, 2 * minute),
            ("success", 300, 3 * minute),
            ("failure", 50, 4 * minute),
            ("internal_error", None, 5 * minute),  # excluded from availability
            ("success", 999, timedelta(days=3)),  # outside the 24h period
        ],
    )
    metrics = client.get(f"/api/services/{service['id']}/metrics?period=24h", headers=auth).json()

    assert metrics["total_checks"] == 5
    assert metrics["successful_checks"] == 3
    assert metrics["failed_checks"] == 1
    assert metrics["excluded_checks"] == 1
    assert metrics["availability"] == 75.0
    assert metrics["avg_response_ms"] == 200.0  # only successful responses
    assert metrics["min_response_ms"] == 100
    assert metrics["max_response_ms"] == 300
    assert metrics["p95_response_ms"] == 290.0
    assert sum(point["checks"] for point in metrics["series"]) == 5

    week = client.get(f"/api/services/{service['id']}/metrics?period=7d", headers=auth).json()
    assert week["total_checks"] == 6
    assert week["availability"] == 80.0


def test_metrics_without_checks_are_null(client: TestClient, auth, create_service):
    service = create_service()
    metrics = client.get(f"/api/services/{service['id']}/metrics", headers=auth).json()
    assert metrics["availability"] is None
    assert metrics["avg_response_ms"] is None
    assert metrics["total_checks"] == 0
    assert metrics["series"] == []


def test_invalid_period_is_rejected(client: TestClient, auth, create_service):
    service = create_service()
    response = client.get(f"/api/services/{service['id']}/metrics?period=1y", headers=auth)
    assert response.status_code == 422


def test_dashboard_summary(client: TestClient, auth, db, create_service, transport):
    a = create_service(name="Alpha", url="https://a.example.com")
    b = create_service(name="Beta", url="https://b.example.com")
    create_service(name="Gamma", url="https://c.example.com", is_active=False)

    transport.respond(200)
    client.post(f"/api/services/{a['id']}/check", headers=auth)
    transport.respond(500)
    for _ in range(3):
        client.post(f"/api/services/{b['id']}/check", headers=auth)

    summary = client.get("/api/dashboard/summary?period=24h", headers=auth).json()
    assert summary["total_services"] == 3
    assert summary["online"] == 1
    assert summary["offline"] == 1
    assert summary["paused"] == 1
    assert summary["active_incidents"] == 1
    assert summary["unread_notifications"] == 1
    assert summary["avg_availability"] == 50.0  # mean of A=100% and B=0%
    by_name = {c["name"]: c for c in summary["comparison"]}
    assert by_name["Alpha"]["availability"] == 100.0
    assert by_name["Beta"]["availability"] == 0.0
    assert by_name["Gamma"]["availability"] is None
    assert sum(p["checks"] for p in summary["series"]) == 4


def test_dashboard_empty_state(client: TestClient, auth):
    summary = client.get("/api/dashboard/summary", headers=auth).json()
    assert summary["total_services"] == 0
    assert summary["avg_availability"] is None
    assert summary["series"] == [] and summary["comparison"] == []


def test_service_list_includes_uptime(client: TestClient, auth, create_service, transport):
    service = create_service()
    transport.respond(200)
    client.post(f"/api/services/{service['id']}/check", headers=auth)
    items = client.get("/api/services", headers=auth).json()["items"]
    assert items[0]["uptime_24h"] == 100.0
