"""Executes a single HTTP check against a monitored URL, safely."""

import time
from dataclasses import dataclass

import httpx

from app.core.config import get_settings
from app.models.enums import CheckResult, HttpMethod
from app.utils.url_guard import (
    DNSResolutionError,
    Resolver,
    UnsafeURLError,
    parse_monitoring_url,
    resolve_public_addresses,
    system_resolver,
)

MAX_ERROR_LENGTH = 500


@dataclass(frozen=True)
class ProbeOutcome:
    result: CheckResult
    status_code: int | None = None
    response_time_ms: int | None = None
    error_message: str | None = None


class HttpProber:
    """Sends the request with DNS pinning and manual, re-validated redirects.

    ``transport`` and ``resolver`` are injectable so the prober can be tested
    without network access.
    """

    def __init__(
        self,
        resolver: Resolver = system_resolver,
        transport: httpx.BaseTransport | None = None,
        max_redirects: int | None = None,
    ) -> None:
        settings = get_settings()
        self._resolver = resolver
        self._transport = transport
        self._max_redirects = settings.max_redirects if max_redirects is None else max_redirects
        self._user_agent = settings.monitor_user_agent

    def probe(
        self,
        url: str,
        method: HttpMethod,
        timeout_seconds: float,
        expected_status: int | None = None,
    ) -> ProbeOutcome:
        started = time.perf_counter()

        def elapsed_ms() -> int:
            return int((time.perf_counter() - started) * 1000)

        try:
            response_status = self._follow(url, method, timeout_seconds, started)
        except DNSResolutionError as exc:
            return ProbeOutcome(CheckResult.CONNECTION_ERROR, None, elapsed_ms(), str(exc))
        except UnsafeURLError as exc:
            return ProbeOutcome(CheckResult.BLOCKED, None, None, str(exc))
        except httpx.TimeoutException:
            return ProbeOutcome(
                CheckResult.TIMEOUT,
                None,
                elapsed_ms(),
                f"Sem resposta em {timeout_seconds:g}s (timeout).",
            )
        except TooManyRedirectsError as exc:
            return ProbeOutcome(CheckResult.FAILURE, exc.status_code, elapsed_ms(), str(exc))
        except httpx.TransportError as exc:
            return ProbeOutcome(
                CheckResult.CONNECTION_ERROR,
                None,
                elapsed_ms(),
                _describe_transport_error(exc),
            )

        response_time = elapsed_ms()
        if _is_expected(response_status, expected_status):
            return ProbeOutcome(CheckResult.SUCCESS, response_status, response_time)
        expectation = str(expected_status) if expected_status else "2xx/3xx"
        return ProbeOutcome(
            CheckResult.FAILURE,
            response_status,
            response_time,
            f"Status HTTP {response_status} inesperado (esperado {expectation}).",
        )

    def _follow(
        self, raw_url: str, method: HttpMethod, timeout_seconds: float, started: float
    ) -> int:
        current = parse_monitoring_url(raw_url)
        with httpx.Client(
            transport=self._transport,
            follow_redirects=False,
            trust_env=False,  # never route probes through environment proxies
            verify=True,
        ) as client:
            last_status: int | None = None
            for _ in range(self._max_redirects + 1):
                remaining = timeout_seconds - (time.perf_counter() - started)
                if remaining <= 0:
                    raise httpx.ReadTimeout("deadline exceeded")

                address = resolve_public_addresses(current, self._resolver)[0]
                request = self._pinned_request(client, current, address, method, remaining)
                response = client.send(request, stream=True)
                response.close()  # status + headers are enough; never download bodies

                last_status = response.status_code
                location = response.headers.get("location")
                if response.is_redirect and location:
                    current = parse_monitoring_url(str(current.join(location)))
                    continue
                return response.status_code
            raise TooManyRedirectsError(self._max_redirects, last_status)

    def _pinned_request(
        self,
        client: httpx.Client,
        url: httpx.URL,
        address: str,
        method: HttpMethod,
        timeout: float,
    ) -> httpx.Request:
        """Build a request that connects to ``address`` while keeping Host/SNI = original host.

        TLS certificates are still verified against the original hostname via the
        ``sni_hostname`` extension, so pinning does not weaken HTTPS.
        """
        host_header = url.netloc.decode("ascii")
        pinned_url = url.copy_with(host=address)
        extensions: dict[str, object] = {
            "timeout": httpx.Timeout(timeout).as_dict(),
        }
        if url.scheme == "https":
            extensions["sni_hostname"] = url.host
        return client.build_request(
            method.value,
            pinned_url,
            headers={
                "Host": host_header,
                "User-Agent": self._user_agent,
                "Accept": "*/*",
            },
            extensions=extensions,
        )


class TooManyRedirectsError(Exception):
    def __init__(self, limit: int, status_code: int | None = None) -> None:
        super().__init__(f"Mais de {limit} redirecionamentos.")
        self.status_code = status_code


def _is_expected(status_code: int, expected: int | None) -> bool:
    if expected is not None:
        return status_code == expected
    return 200 <= status_code < 400


def _describe_transport_error(exc: httpx.TransportError) -> str:
    if isinstance(exc, httpx.ConnectError):
        prefix = "Falha de conexão"
    elif isinstance(exc, httpx.RemoteProtocolError):
        prefix = "Resposta HTTP inválida"
    else:
        prefix = "Erro de rede"
    detail = str(exc) or exc.__class__.__name__
    return f"{prefix}: {detail}"[:MAX_ERROR_LENGTH]
