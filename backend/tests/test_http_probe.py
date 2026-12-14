import httpx

from app.models import CheckResult, HttpMethod
from app.services.http_probe import HttpProber
from tests.conftest import PUBLIC_IP, TransportStub, fake_resolver


def probe(transport: TransportStub, url="https://api.example.com/health", **kwargs):
    prober = HttpProber(resolver=fake_resolver, transport=httpx.MockTransport(transport))
    return prober.probe(
        url, kwargs.pop("method", HttpMethod.GET), kwargs.pop("timeout", 5), **kwargs
    )


def test_success_records_status_and_latency(transport: TransportStub):
    transport.respond(200)
    outcome = probe(transport)
    assert outcome.result is CheckResult.SUCCESS
    assert outcome.status_code == 200
    assert outcome.response_time_ms is not None and outcome.response_time_ms >= 0
    assert outcome.error_message is None


def test_connects_to_validated_ip_but_keeps_host_header(transport: TransportStub):
    probe(transport)
    request = transport.requests[0]
    assert request.url.host == PUBLIC_IP  # DNS pinning
    assert request.headers["host"] == "api.example.com"
    assert request.extensions["sni_hostname"] == "api.example.com"
    assert request.headers["user-agent"].startswith("PulseMonitor")


def test_unexpected_status_is_failure(transport: TransportStub):
    transport.respond(503)
    outcome = probe(transport)
    assert outcome.result is CheckResult.FAILURE
    assert outcome.status_code == 503
    assert "503" in outcome.error_message


def test_expected_status_code_is_respected(transport: TransportStub):
    transport.respond(204)
    assert probe(transport, expected_status=204).result is CheckResult.SUCCESS
    assert probe(transport, expected_status=200).result is CheckResult.FAILURE


def test_timeout_is_classified(transport: TransportStub):
    transport.fail(httpx.ReadTimeout("timed out"))
    outcome = probe(transport, timeout=3)
    assert outcome.result is CheckResult.TIMEOUT
    assert "3s" in outcome.error_message
    assert outcome.status_code is None


def test_connection_error_is_classified(transport: TransportStub):
    transport.fail(httpx.ConnectError("Connection refused"))
    outcome = probe(transport)
    assert outcome.result is CheckResult.CONNECTION_ERROR
    assert "Connection refused" in outcome.error_message


def test_dns_failure_is_connection_error(transport: TransportStub):
    outcome = probe(transport, url="https://nx.example.com")
    assert outcome.result is CheckResult.CONNECTION_ERROR
    assert transport.requests == []


def test_redirect_to_public_host_is_followed(transport: TransportStub):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.headers["host"] == "api.example.com":
            return httpx.Response(301, headers={"location": "https://www.example.com/ok"})
        return httpx.Response(200)

    transport.handler = handler
    outcome = probe(transport)
    assert outcome.result is CheckResult.SUCCESS
    assert [r.headers["host"] for r in transport.requests] == ["api.example.com", "www.example.com"]


def test_redirect_to_private_address_is_blocked(transport: TransportStub):
    transport.respond(302, headers={"location": "http://169.254.169.254/latest/meta-data"})
    outcome = probe(transport)
    assert outcome.result is CheckResult.BLOCKED
    assert len(transport.requests) == 1  # the internal address was never contacted


def test_redirect_to_hostname_resolving_privately_is_blocked(transport: TransportStub):
    transport.respond(302, headers={"location": "http://internal.example.com/"})
    assert probe(transport).result is CheckResult.BLOCKED
    assert len(transport.requests) == 1


def test_redirect_loop_is_limited(transport: TransportStub):
    transport.respond(302, headers={"location": "https://api.example.com/health"})
    outcome = probe(transport)
    assert outcome.result is CheckResult.FAILURE
    assert "redirecionamentos" in outcome.error_message


def test_private_target_is_blocked_at_check_time(transport: TransportStub):
    outcome = probe(transport, url="http://internal.example.com")
    assert outcome.result is CheckResult.BLOCKED
    assert transport.requests == []


def test_head_method_is_used(transport: TransportStub):
    probe(transport, method=HttpMethod.HEAD)
    assert transport.requests[0].method == "HEAD"
