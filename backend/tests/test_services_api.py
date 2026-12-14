from fastapi.testclient import TestClient


def test_create_service(client: TestClient, auth, create_service):
    service = create_service(description="Gateway principal", http_method="HEAD", is_public=True)
    assert service["id"]
    assert service["status"] == "pending"
    assert service["http_method"] == "HEAD"
    assert service["is_public"] is True
    assert service["next_check_at"] is not None
    assert service["uptime_24h"] is None


def test_create_uses_account_defaults(client: TestClient, auth):
    response = client.post(
        "/api/services",
        json={"name": "Site", "url": "https://example.com"},
        headers=auth,
    )
    assert response.status_code == 201
    assert response.json()["interval_seconds"] == 300
    assert response.json()["timeout_seconds"] == 10


def test_create_inactive_service_starts_paused(create_service):
    service = create_service(is_active=False)
    assert service["status"] == "paused"
    assert service["next_check_at"] is None


def test_url_validation(client: TestClient, auth):
    for url in ("ftp://example.com", "http://localhost:8000", "http://10.1.2.3", "nada"):
        response = client.post(
            "/api/services", json={"name": f"svc {url}", "url": url}, headers=auth
        )
        assert response.status_code == 422, url
        assert response.json()["error"]["code"] == "validation_error"


def test_timeout_must_be_below_interval(client: TestClient, auth):
    response = client.post(
        "/api/services",
        json={
            "name": "x1",
            "url": "https://example.com",
            "interval_seconds": 30,
            "timeout_seconds": 30,
        },
        headers=auth,
    )
    assert response.status_code == 422


def test_interval_bounds(client: TestClient, auth):
    response = client.post(
        "/api/services",
        json={"name": "x1", "url": "https://example.com", "interval_seconds": 5},
        headers=auth,
    )
    assert response.status_code == 422


def test_method_must_be_safe(client: TestClient, auth):
    response = client.post(
        "/api/services",
        json={"name": "x1", "url": "https://example.com", "http_method": "DELETE"},
        headers=auth,
    )
    assert response.status_code == 422


def test_duplicate_name_conflict_same_user(client: TestClient, auth, create_service):
    create_service(name="Billing")
    response = client.post(
        "/api/services", json={"name": "billing", "url": "https://example.com"}, headers=auth
    )
    assert response.status_code == 409


def test_list_with_search_filter_and_pagination(client: TestClient, auth, create_service):
    for index in range(5):
        create_service(name=f"Serviço {index}", url=f"https://s{index}.example.com")
    create_service(name="Pausado", is_active=False)

    page = client.get("/api/services?page=1&page_size=2", headers=auth).json()
    assert page["total"] == 6 and len(page["items"]) == 2 and page["page_size"] == 2

    found = client.get("/api/services?search=s3.example", headers=auth).json()
    assert [s["name"] for s in found["items"]] == ["Serviço 3"]

    paused = client.get("/api/services?status=paused", headers=auth).json()
    assert [s["name"] for s in paused["items"]] == ["Pausado"]

    assert client.get("/api/services?page_size=500", headers=auth).status_code == 422


def full_body(**overrides) -> dict:
    """A complete PUT body (PUT replaces the resource, so every field is required)."""
    return {
        "name": "API de Pagamentos",
        "url": "https://api.example.com/health",
        "description": None,
        "http_method": "GET",
        "expected_status_code": None,
        "interval_seconds": 60,
        "timeout_seconds": 5,
        "is_active": True,
        "is_public": False,
    } | overrides


def test_get_update_delete(client: TestClient, auth, create_service):
    service = create_service()
    url = f"/api/services/{service['id']}"
    assert client.get(url, headers=auth).json()["name"] == "API de Pagamentos"

    updated = client.put(
        url,
        json=full_body(
            name="API de Pagamentos v2",
            url="https://v2.example.com/health",
            interval_seconds=120,
            timeout_seconds=10,
            expected_status_code=204,
        ),
        headers=auth,
    )
    assert updated.status_code == 200
    body = updated.json()
    assert body["name"] == "API de Pagamentos v2"
    assert body["expected_status_code"] == 204
    assert body["status"] == "pending"

    assert client.delete(url, headers=auth).status_code == 204
    assert client.get(url, headers=auth).status_code == 404


def test_update_rejects_private_url(client: TestClient, auth, create_service):
    service = create_service()
    response = client.put(
        f"/api/services/{service['id']}",
        json=full_body(url="http://internal.example.com"),
        headers=auth,
    )
    assert response.status_code == 422
    assert response.json()["error"]["details"]["field"] == "url"


def test_pause_and_resume(client: TestClient, auth, create_service):
    service = create_service()
    paused = client.post(f"/api/services/{service['id']}/pause", headers=auth).json()
    assert paused["is_active"] is False and paused["status"] == "paused"
    resumed = client.post(f"/api/services/{service['id']}/resume", headers=auth).json()
    assert resumed["is_active"] is True and resumed["status"] == "pending"
    assert resumed["next_check_at"] is not None


def test_unknown_service_is_404(client: TestClient, auth):
    response = client.get("/api/services/00000000-0000-0000-0000-000000000000", headers=auth)
    assert response.status_code == 404
    assert client.get("/api/services/not-a-uuid", headers=auth).status_code == 422
