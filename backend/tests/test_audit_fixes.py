"""Regression tests for the problems found in the 2026-12-13 audit."""

import uuid

import pytest
import redis
from fastapi.testclient import TestClient
from sqlalchemy import event, update

from app.core.cache import RedisCache
from app.core.config import get_settings
from app.database.session import engine
from app.models import MonitoredService, ServiceStatus
from app.repositories.service_repository import ServiceRepository
from app.repositories.user_repository import UserRepository

# --------------------------------------------------------------------------- unknown fields


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("post", "/api/services", {"name": "Typo", "url": "https://x.example.com", "intervalo": 5}),
        ("put", "/api/account/preferences", {"failure_threshold": 3, "extra": True}),
        ("patch", "/api/account/profile", {"full_name": "Ana", "is_admin": True}),
    ],
)
def test_unknown_fields_are_rejected(client: TestClient, auth, method, path, body):
    response = getattr(client, method)(path, json=body, headers=auth)
    assert response.status_code == 422
    details = response.json()["error"]["details"]
    unknown = next(d for d in details if d["field"] in {"intervalo", "extra", "is_admin"})
    assert unknown["message"] == "Campo não permitido."


def test_unknown_field_on_public_endpoint_is_rejected(client: TestClient):
    response = client.post(
        "/api/auth/register",
        json={"email": "x@example.com", "full_name": "Xavier", "password": "Senha123", "role": "x"},
    )
    assert response.status_code == 422


# --------------------------------------------------------------------------- PUT / PATCH


def test_put_requires_every_field(client: TestClient, auth, create_service):
    service = create_service(is_public=True, description="Pagamentos")
    response = client.put(
        f"/api/services/{service['id']}",
        json={"name": service["name"], "url": service["url"]},
        headers=auth,
    )
    assert response.status_code == 422
    missing = {d["field"] for d in response.json()["error"]["details"]}
    assert {"is_public", "description", "is_active"} <= missing
    # Nothing was changed by the rejected request.
    current = client.get(f"/api/services/{service['id']}", headers=auth).json()
    assert current["is_public"] is True and current["description"] == "Pagamentos"


def test_patch_changes_only_the_fields_sent(client: TestClient, auth, create_service):
    service = create_service(is_public=True, description="Pagamentos")
    response = client.patch(
        f"/api/services/{service['id']}", json={"interval_seconds": 300}, headers=auth
    )
    assert response.status_code == 200
    body = response.json()
    assert body["interval_seconds"] == 300
    assert body["is_public"] is True
    assert body["description"] == "Pagamentos"
    assert body["name"] == service["name"] and body["url"] == service["url"]


def test_patch_validates_the_merged_result(client: TestClient, auth, create_service):
    service = create_service(interval_seconds=60, timeout_seconds=5)
    url = f"/api/services/{service['id']}"
    # timeout alone is valid, but not against the stored interval of 60 s.
    response = client.patch(url, json={"timeout_seconds": 30, "interval_seconds": 30}, headers=auth)
    assert response.status_code == 422
    assert client.patch(url, json={"name": None}, headers=auth).status_code == 422
    blocked = client.patch(url, json={"url": "http://internal.example.com"}, headers=auth)
    assert blocked.status_code == 422
    assert client.get(url, headers=auth).json()["timeout_seconds"] == 5


def test_patch_can_pause_and_resume(client: TestClient, auth, create_service):
    service = create_service()
    url = f"/api/services/{service['id']}"
    assert client.patch(url, json={"is_active": False}, headers=auth).json()["status"] == "paused"
    assert client.patch(url, json={"is_active": True}, headers=auth).json()["status"] == "pending"


# --------------------------------------------------------------------------- concurrency → 409


def test_duplicate_name_that_slips_past_the_check_is_409_not_500(
    client: TestClient, auth, create_service, monkeypatch
):
    create_service(name="API Pagamentos")
    # Simulate a concurrent request: the application-level check sees no duplicate...
    monkeypatch.setattr(ServiceRepository, "name_exists", lambda *a, **k: False)
    # ...and the database still refuses it, case-insensitively.
    response = client.post(
        "/api/services",
        json={"name": "api PAGAMENTOS", "url": "https://other.example.com"},
        headers=auth,
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "conflict"


def test_duplicate_slug_that_slips_past_the_check_is_409_not_500(
    client: TestClient, register, monkeypatch
):
    first = register("ana@example.com")
    second = register("bruno@example.com")
    body = {"status_page_slug": "acme"}
    assert client.put("/api/account/status-page", json=body, headers=first).status_code == 200
    monkeypatch.setattr(UserRepository, "slug_taken", lambda *a, **k: False)
    response = client.put("/api/account/status-page", json=body, headers=second)
    assert response.status_code == 409


# --------------------------------------------------------------------------- public status page


@pytest.fixture
def public_page(client: TestClient, auth, create_service):
    client.put("/api/account/status-page", json={"status_page_slug": "acme"}, headers=auth)
    return create_service(name="API Pública", url="https://public.example.com", is_public=True)


def test_public_page_is_cached(client: TestClient, db, public_page):
    first = client.get("/api/public/status/acme")
    assert first.headers["cache-control"] == "public, max-age=30"
    assert first.json()["services"][0]["status"] == "pending"

    # A change that does not go through the API (e.g. a check result) is served from
    # cache until the entry expires: the database is not queried again.
    db.execute(
        update(MonitoredService)
        .where(MonitoredService.id == uuid.UUID(public_page["id"]))
        .values(status=ServiceStatus.DOWN)
    )
    db.commit()
    assert client.get("/api/public/status/acme").json() == first.json()


def test_public_page_cache_is_invalidated_when_a_service_goes_private(
    client: TestClient, auth, public_page
):
    assert len(client.get("/api/public/status/acme").json()["services"]) == 1
    client.patch(f"/api/services/{public_page['id']}", json={"is_public": False}, headers=auth)
    assert client.get("/api/public/status/acme").json()["services"] == []


def test_old_slug_stops_answering_immediately(client: TestClient, auth, public_page):
    assert client.get("/api/public/status/acme").status_code == 200
    client.put("/api/account/status-page", json={"status_page_slug": "acme-2"}, headers=auth)
    assert client.get("/api/public/status/acme").status_code == 404
    assert client.get("/api/public/status/acme-2").status_code == 200


def test_public_page_is_rate_limited(client: TestClient, public_page, monkeypatch):
    monkeypatch.setattr(get_settings(), "public_rate_limit_per_minute", 3)
    codes = [client.get("/api/public/status/acme").status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]


def test_public_page_query_count_does_not_grow_with_services(
    client: TestClient, auth, create_service, cache
):
    client.put("/api/account/status-page", json={"status_page_slug": "acme"}, headers=auth)

    def queries_for_page() -> int:
        cache.delete("pulse:public-status:acme")
        count = 0

        def count_query(*_args):
            nonlocal count
            count += 1

        event.listen(engine, "before_cursor_execute", count_query)
        try:
            assert client.get("/api/public/status/acme").status_code == 200
        finally:
            event.remove(engine, "before_cursor_execute", count_query)
        return count

    create_service(name="Serviço 1", url="https://s1.example.com", is_public=True)
    with_one = queries_for_page()
    for i in range(2, 6):
        create_service(name=f"Serviço {i}", url=f"https://s{i}.example.com", is_public=True)
    assert queries_for_page() == with_one  # was one extra query per service before the fix


# --------------------------------------------------------------------------- OpenAPI errors


def test_openapi_documents_error_envelope(client: TestClient):
    spec = client.get("/api/openapi.json").json()
    error_ref = {"$ref": "#/components/schemas/ErrorResponse"}

    def schema(path: str, method: str, status: str) -> dict:
        response = spec["paths"][path][method]["responses"][status]
        return response["content"]["application/json"]["schema"]

    assert schema("/api/services", "get", "401") == error_ref
    assert schema("/api/services/{service_id}", "get", "404") == error_ref
    assert schema("/api/services/{service_id}", "patch", "409") == error_ref
    assert schema("/api/services", "post", "422") == error_ref
    assert schema("/api/auth/login", "post", "429") == error_ref
    assert schema("/api/public/status/{slug}", "get", "429") == error_ref
    assert "401" not in spec["paths"]["/api/public/status/{slug}"]["get"]["responses"]
    assert "HTTPValidationError" not in spec["components"]["schemas"]


# --------------------------------------------------------------------------- Redis cache


class FakeRedis:
    def __init__(self, broken: bool = False) -> None:
        self.data: dict[str, bytes] = {}
        self.broken = broken

    def _check(self) -> None:
        if self.broken:
            raise redis.ConnectionError("down")

    def get(self, key):
        self._check()
        return self.data.get(key)

    def set(self, key, value, ex=None):
        self._check()
        self.data[key] = value.encode()

    def delete(self, key):
        self._check()
        self.data.pop(key, None)


def test_redis_cache_round_trip():
    cache = RedisCache(FakeRedis())  # type: ignore[arg-type]
    cache.set("k", "valor", 30)
    assert cache.get("k") == "valor"
    cache.delete("k")
    assert cache.get("k") is None


def test_redis_cache_fails_open():
    cache = RedisCache(FakeRedis(broken=True))  # type: ignore[arg-type]
    cache.set("k", "v", 30)  # no exception: the page is just computed every time
    cache.delete("k")
    assert cache.get("k") is None
