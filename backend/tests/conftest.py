"""Test configuration.

Tests run against a REAL PostgreSQL database (``TEST_DATABASE_URL``): the
schema is created through the Alembic migrations, so migrations are tested
too, and PostgreSQL-specific SQL (percentiles, time buckets, partial unique
indexes, SKIP LOCKED) is exercised for real. No test touches the network:
DNS resolution and HTTP transport are replaced by in-memory fakes.
"""

import os
import socket
from collections.abc import Callable, Iterator
from pathlib import Path


def _test_database_url() -> str:
    """TEST_DATABASE_URL from the environment, else from backend/.env, else a default."""
    if url := os.environ.get("TEST_DATABASE_URL"):
        return url
    env_file = Path(__file__).resolve().parents[1] / ".env"
    if env_file.is_file():
        for line in env_file.read_text().splitlines():
            if line.startswith("TEST_DATABASE_URL="):
                return line.split("=", 1)[1].strip()
    return "postgresql+psycopg://pulse:pulse@localhost:5432/pulsemonitor_test"


os.environ["ENVIRONMENT"] = "test"
os.environ["DATABASE_URL"] = _test_database_url()
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-that-is-long-enough-1234567890")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/15")

import httpx
import pytest
from alembic.config import Config
from fastapi import Depends
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from alembic import command
from app.api.routes.auth import get_auth_service
from app.api.routes.services import get_monitoring_service, get_service_manager
from app.core import cache as cache_module
from app.core.cache import InMemoryCache
from app.core.rate_limit import InMemoryRateLimiter, get_rate_limiter
from app.database.base import Base
from app.database.session import SessionLocal, engine, get_db
from app.main import app
from app.services.auth_service import AuthService
from app.services.email import EmailMessage
from app.services.http_probe import HttpProber
from app.services.monitoring_service import MonitoringService
from app.services.service_manager import ServiceManager

PUBLIC_IP = "93.184.216.34"
DNS_TABLE = {
    "internal.example.com": ["10.0.0.5"],
    "mixed.example.com": [PUBLIC_IP, "127.0.0.1"],
    "metadata.example.com": ["169.254.169.254"],
}


def fake_resolver(host: str, port: int) -> list[str]:
    if host.startswith("nx."):
        raise socket.gaierror("Name or service not known")
    return DNS_TABLE.get(host, [PUBLIC_IP])


@pytest.fixture(scope="session", autouse=True)
def _database() -> Iterator[None]:
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public;"))
    config = Config("alembic.ini")
    command.upgrade(config, "head")
    yield
    engine.dispose()


@pytest.fixture(autouse=True)
def _clean_tables() -> Iterator[None]:
    yield
    tables = ", ".join(t.name for t in Base.metadata.sorted_tables)
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))


class OutgoingMail:
    def __init__(self) -> None:
        self.messages: list[EmailMessage] = []

    def send(self, message: EmailMessage) -> None:
        self.messages.append(message)


class TransportStub:
    """Programmable HTTP transport: each test decides how the 'internet' answers."""

    def __init__(self) -> None:
        self.handler: Callable[[httpx.Request], httpx.Response] = lambda r: httpx.Response(200)
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return self.handler(request)

    def respond(self, status_code: int = 200, **kwargs) -> None:
        self.handler = lambda r: httpx.Response(status_code, **kwargs)

    def fail(self, exc: Exception) -> None:
        def raise_(request: httpx.Request) -> httpx.Response:
            raise exc

        self.handler = raise_


@pytest.fixture
def db() -> Iterator[Session]:
    session = SessionLocal()
    yield session
    session.close()


@pytest.fixture
def transport() -> TransportStub:
    return TransportStub()


@pytest.fixture
def prober(transport: TransportStub) -> HttpProber:
    return HttpProber(resolver=fake_resolver, transport=httpx.MockTransport(transport))


@pytest.fixture
def mailbox() -> OutgoingMail:
    return OutgoingMail()


@pytest.fixture
def limiter() -> InMemoryRateLimiter:
    return InMemoryRateLimiter()


@pytest.fixture(autouse=True)
def cache(monkeypatch: pytest.MonkeyPatch) -> InMemoryCache:
    """A fresh cache per test, so a cached public page never leaks between tests."""
    fresh = InMemoryCache()
    monkeypatch.setattr(cache_module, "_cache", fresh)
    return fresh


@pytest.fixture
def client(
    prober: HttpProber, mailbox: OutgoingMail, limiter: InMemoryRateLimiter
) -> Iterator[TestClient]:
    def manager_override(db: Session = Depends(get_db)):
        return ServiceManager(db, resolver=fake_resolver)

    def monitoring_override(db: Session = Depends(get_db)):
        return MonitoringService(db, prober=prober)

    def auth_override(db: Session = Depends(get_db)):
        return AuthService(db, mailbox)

    app.dependency_overrides[get_service_manager] = manager_override
    app.dependency_overrides[get_monitoring_service] = monitoring_override
    app.dependency_overrides[get_auth_service] = auth_override
    app.dependency_overrides[get_rate_limiter] = lambda: limiter
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


AuthHeaders = dict[str, str]


@pytest.fixture
def register(client: TestClient) -> Callable[..., AuthHeaders]:
    def _register(email: str = "ana@example.com", password: str = "Senha123") -> AuthHeaders:
        response = client.post(
            "/api/auth/register",
            json={"email": email, "full_name": "Ana Souza", "password": password},
        )
        assert response.status_code == 201, response.text
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    return _register


@pytest.fixture
def auth(register: Callable[..., AuthHeaders]) -> AuthHeaders:
    return register()


@pytest.fixture
def create_service(client: TestClient, auth: AuthHeaders) -> Callable[..., dict]:
    def _create(headers: AuthHeaders | None = None, **overrides) -> dict:
        payload = {
            "name": "API de Pagamentos",
            "url": "https://api.example.com/health",
            "interval_seconds": 60,
            "timeout_seconds": 5,
        } | overrides
        response = client.post("/api/services", json=payload, headers=headers or auth)
        assert response.status_code == 201, response.text
        return response.json()

    return _create
