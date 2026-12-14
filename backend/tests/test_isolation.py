"""A user must never see or modify another user's data."""

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def other(register):
    return register("bruno@example.com")


def test_services_are_invisible_to_other_users(client: TestClient, auth, other, create_service):
    service = create_service()
    sid = service["id"]

    assert client.get("/api/services", headers=other).json()["total"] == 0
    for method, path in [
        ("get", f"/api/services/{sid}"),
        ("delete", f"/api/services/{sid}"),
        ("post", f"/api/services/{sid}/pause"),
        ("post", f"/api/services/{sid}/resume"),
        ("post", f"/api/services/{sid}/check"),
        ("get", f"/api/services/{sid}/checks"),
        ("get", f"/api/services/{sid}/metrics"),
    ]:
        response = getattr(client, method)(path, headers=other)
        assert response.status_code == 404, (method, path)

    full_body = {
        "name": "hack",
        "url": "https://evil.example.com",
        "description": None,
        "http_method": "GET",
        "expected_status_code": None,
        "interval_seconds": 60,
        "timeout_seconds": 5,
        "is_active": True,
        "is_public": True,
    }
    response = client.put(f"/api/services/{sid}", json=full_body, headers=other)
    assert response.status_code == 404
    response = client.patch(f"/api/services/{sid}", json={"name": "hack"}, headers=other)
    assert response.status_code == 404
    assert client.get(f"/api/services/{sid}", headers=auth).json()["name"] == "API de Pagamentos"


def test_same_service_name_allowed_for_different_users(create_service, other):
    create_service(name="Site")
    create_service(headers=other, name="Site")


def test_incidents_and_notifications_are_isolated(
    client: TestClient, auth, other, create_service, transport
):
    service = create_service()
    transport.respond(500)
    for _ in range(3):
        client.post(f"/api/services/{service['id']}/check", headers=auth)

    incidents = client.get("/api/incidents", headers=auth).json()
    assert incidents["total"] == 1
    incident_id = incidents["items"][0]["id"]
    notification_id = client.get("/api/notifications", headers=auth).json()["items"][0]["id"]

    assert client.get("/api/incidents", headers=other).json()["total"] == 0
    assert client.get(f"/api/incidents/{incident_id}", headers=other).status_code == 404
    assert (
        client.patch(
            f"/api/incidents/{incident_id}", json={"status": "identified"}, headers=other
        ).status_code
        == 404
    )
    assert client.get("/api/notifications", headers=other).json()["total"] == 0
    assert (
        client.patch(f"/api/notifications/{notification_id}/read", headers=other).status_code == 404
    )
    dashboard = client.get("/api/dashboard/summary", headers=other).json()
    assert dashboard["total_services"] == 0 and dashboard["active_incidents"] == 0
