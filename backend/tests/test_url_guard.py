import pytest

from app.utils.url_guard import (
    DNSResolutionError,
    UnsafeURLError,
    is_public_ip,
    validate_monitoring_url,
)
from tests.conftest import fake_resolver


@pytest.mark.parametrize(
    "url",
    [
        "http://localhost/admin",
        "http://127.0.0.1:6379",
        "http://10.0.0.1",
        "http://172.16.5.4",
        "http://192.168.0.10",
        "http://169.254.169.254/latest/meta-data/",
        "http://100.64.0.1",
        "http://0.0.0.0",
        "http://[::1]/",
        "http://[::ffff:127.0.0.1]/",
        "http://[fd00::1]/",
        "http://[fe80::1]/",
        "http://[64:ff9b::a00:1]/",
        "http://224.0.0.1",
        "http://metadata.google.internal",
        "http://printer.local",
        "http://service.internal/health",
        "http://intranet",
        "ftp://example.com",
        "file:///etc/passwd",
        "gopher://example.com",
        "http://user:pass@example.com",
        "http://internal.example.com",  # resolves to 10.0.0.5
        "http://metadata.example.com",  # resolves to 169.254.169.254
        "http://mixed.example.com",  # one public + one loopback answer
        "",
        "not a url",
    ],
)
def test_unsafe_urls_are_rejected(url: str):
    with pytest.raises(UnsafeURLError):
        validate_monitoring_url(url, fake_resolver)


@pytest.mark.parametrize(
    "url",
    [
        "https://api.example.com/health",
        "http://example.com:8080/status?full=1",
        "https://93.184.216.34/",
    ],
)
def test_public_urls_are_accepted(url: str):
    assert validate_monitoring_url(url, fake_resolver).startswith("http")


def test_unresolvable_domain_raises_dns_error():
    with pytest.raises(DNSResolutionError):
        validate_monitoring_url("https://nx.example.com", fake_resolver)


@pytest.mark.parametrize(
    ("address", "expected"),
    [("8.8.8.8", True), ("2606:4700::1111", True), ("127.0.0.1", False), ("::", False)],
)
def test_is_public_ip(address: str, expected: bool):
    assert is_public_ip(address) is expected
