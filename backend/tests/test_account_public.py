from fastapi.testclient import TestClient


def test_update_profile(client: TestClient, auth):
    response = client.patch("/api/account/profile", json={"full_name": "Ana Lima"}, headers=auth)
    assert response.status_code == 200
    assert client.get("/api/auth/me", headers=auth).json()["full_name"] == "Ana Lima"


def test_preferences_validation(client: TestClient, auth):
    bad = client.put(
        "/api/account/preferences",
        json={
            "failure_threshold": 3,
            "default_interval_seconds": 30,
            "default_timeout_seconds": 30,
            "notify_on_recovery": True,
        },
        headers=auth,
    )
    assert bad.status_code == 422
    out_of_range = client.put(
        "/api/account/preferences",
        json={
            "failure_threshold": 50,
            "default_interval_seconds": 60,
            "default_timeout_seconds": 5,
            "notify_on_recovery": True,
        },
        headers=auth,
    )
    assert out_of_range.status_code == 422


def test_status_page_slug_must_be_unique(client: TestClient, auth, register):
    other = register("bruno@example.com")
    ok = client.put(
        "/api/account/status-page",
        json={"status_page_slug": "Acme-Status", "status_page_title": "Acme"},
        headers=auth,
    )
    assert ok.status_code == 200 and ok.json()["status_page_slug"] == "acme-status"
    taken = client.put(
        "/api/account/status-page", json={"status_page_slug": "acme-status"}, headers=other
    )
    assert taken.status_code == 409
    invalid = client.put(
        "/api/account/status-page", json={"status_page_slug": "não válido!"}, headers=other
    )
    assert invalid.status_code == 422


def test_public_status_page(client: TestClient, auth, create_service, transport):
    client.put(
        "/api/account/status-page",
        json={"status_page_slug": "acme", "status_page_title": "Acme Status"},
        headers=auth,
    )
    public = create_service(name="API Pública", url="https://public.example.com", is_public=True)
    private = create_service(name="Admin interno", url="https://admin.example.com")
    transport.respond(200)
    client.post(f"/api/services/{public['id']}/check", headers=auth)
    transport.respond(500)
    for _ in range(3):
        client.post(f"/api/services/{private['id']}/check", headers=auth)

    response = client.get("/api/public/status/acme")  # no authentication
    assert response.status_code == 200
    page = response.json()
    assert page["title"] == "Acme Status"
    assert page["overall_status"] == "operational"  # the private outage is not exposed
    assert [s["name"] for s in page["services"]] == ["API Pública"]
    assert page["services"][0]["uptime_30d"] == 100.0
    assert len(page["services"][0]["history"]) == 30
    assert page["services"][0]["history"][-1]["availability"] == 100.0
    assert page["active_incidents"] == []

    raw = response.text
    for secret in ("public.example.com", "ana@example.com", public["id"], "admin"):
        assert secret not in raw


def test_public_status_page_reports_outage(client: TestClient, auth, create_service, transport):
    client.put("/api/account/status-page", json={"status_page_slug": "acme"}, headers=auth)
    service = create_service(is_public=True)
    transport.respond(500)
    for _ in range(3):
        client.post(f"/api/services/{service['id']}/check", headers=auth)
    page = client.get("/api/public/status/acme").json()
    assert page["overall_status"] == "outage"
    assert len(page["active_incidents"]) == 1


def test_unknown_status_page_is_404(client: TestClient):
    assert client.get("/api/public/status/nao-existe").status_code == 404


def test_health_and_security_headers(client: TestClient):
    response = client.get("/api/health")
    assert response.json() == {"status": "ok", "database": "ok"}
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"


def test_openapi_docs_available(client: TestClient):
    assert client.get("/api/openapi.json").json()["info"]["title"] == "PulseMonitor API"
