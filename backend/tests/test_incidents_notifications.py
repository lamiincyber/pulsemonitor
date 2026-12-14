from fastapi.testclient import TestClient


def make_incident(client: TestClient, auth, create_service, transport) -> dict:
    service = create_service()
    transport.respond(502)
    for _ in range(3):
        client.post(f"/api/services/{service['id']}/check", headers=auth)
    return client.get("/api/incidents", headers=auth).json()["items"][0]


def test_incident_lifecycle(client: TestClient, auth, create_service, transport):
    incident = make_incident(client, auth, create_service, transport)
    assert incident["status"] == "investigating"
    assert incident["service_name"] == "API de Pagamentos"
    assert "502" in incident["cause"]

    url = f"/api/incidents/{incident['id']}"
    assert client.get(url, headers=auth).json()["id"] == incident["id"]

    identified = client.patch(url, json={"status": "identified"}, headers=auth).json()
    assert identified["status"] == "identified"

    resolved = client.patch(url, json={"status": "resolved"}, headers=auth).json()
    assert resolved["status"] == "resolved" and resolved["resolved_at"] is not None

    again = client.patch(url, json={"status": "identified"}, headers=auth)
    assert again.status_code == 422
    assert client.patch(url, json={"status": "investigating"}, headers=auth).status_code == 422


def test_incident_filters(client: TestClient, auth, create_service, transport):
    make_incident(client, auth, create_service, transport)
    assert client.get("/api/incidents?only_open=true", headers=auth).json()["total"] == 1
    assert client.get("/api/incidents?status=resolved", headers=auth).json()["total"] == 0


def test_pausing_service_closes_open_incident(client: TestClient, auth, create_service, transport):
    incident = make_incident(client, auth, create_service, transport)
    client.post(f"/api/services/{incident['service_id']}/pause", headers=auth)
    assert client.get("/api/incidents?only_open=true", headers=auth).json()["total"] == 0


def test_notifications_read_flow(client: TestClient, auth, create_service, transport):
    make_incident(client, auth, create_service, transport)
    page = client.get("/api/notifications", headers=auth).json()
    assert page["total"] == 1
    notification = page["items"][0]
    assert notification["type"] == "service_down"
    assert notification["read_at"] is None
    assert client.get("/api/notifications/unread-count", headers=auth).json() == {"unread": 1}

    read = client.patch(f"/api/notifications/{notification['id']}/read", headers=auth).json()
    assert read["read_at"] is not None
    assert client.get("/api/notifications/unread-count", headers=auth).json() == {"unread": 0}
    assert client.get("/api/notifications?unread_only=true", headers=auth).json()["total"] == 0


def test_mark_all_read(client: TestClient, auth, create_service, transport):
    make_incident(client, auth, create_service, transport)
    response = client.post("/api/notifications/read-all", headers=auth)
    assert response.status_code == 200
    assert client.get("/api/notifications/unread-count", headers=auth).json() == {"unread": 0}
