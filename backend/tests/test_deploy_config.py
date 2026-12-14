"""Production configuration helpers (hosted PostgreSQL/Redis URLs, CORS origins)."""

import ssl

import pytest

from app.core.config import Settings
from app.workers.celery_app import broker_ssl_options

SECRET = "x" * 40


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        ("postgres://u:p@db.host:5432/app", "postgresql+psycopg://u:p@db.host:5432/app"),
        (
            "postgresql://u:p@db.host/app?sslmode=require",
            "postgresql+psycopg://u:p@db.host/app?sslmode=require",
        ),
        ("postgresql+psycopg://u:p@db.host/app", "postgresql+psycopg://u:p@db.host/app"),
    ],
)
def test_database_url_uses_psycopg_driver(given, expected):
    assert Settings(database_url=given, jwt_secret_key=SECRET).database_url == expected


def test_cors_origins_split_and_trailing_slash_removed():
    settings = Settings(
        cors_origins="https://app.example.com/, http://localhost:5173", jwt_secret_key=SECRET
    )
    assert settings.cors_origins == ["https://app.example.com", "http://localhost:5173"]


def test_rediss_broker_gets_verified_tls():
    assert broker_ssl_options("rediss://default:pw@cache.example.com:6379") == {
        "ssl_cert_reqs": ssl.CERT_REQUIRED
    }
    assert broker_ssl_options("redis://localhost:6379/0") is None


def test_pyproject_dependencies_match_requirements():
    """Vercel installs from pyproject.toml, Docker from requirements.txt: same pins in both."""
    import tomllib
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    pinned = {
        line.strip()
        for line in (root / "requirements.txt").read_text().splitlines()
        if line.strip() and not line.startswith("#")
    }
    declared = set(tomllib.loads((root / "pyproject.toml").read_text())["project"]["dependencies"])
    assert declared == pinned


def test_bare_api_address_redirects_to_docs(client):
    for path in ("/", "/api"):
        response = client.get(path, follow_redirects=False)
        assert response.status_code == 307
        assert response.headers["location"] == "/api/docs"
