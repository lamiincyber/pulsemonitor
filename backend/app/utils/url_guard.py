"""SSRF protection for user-supplied monitoring targets.

A monitoring platform makes HTTP requests to URLs chosen by its users. Without
care, a user could point it at ``http://169.254.169.254`` (cloud metadata),
``http://localhost:6379`` (Redis) or any host in the private network, and use
the monitor as a proxy into our infrastructure (Server-Side Request Forgery).

Defence layers implemented here:

1. Syntax: only http/https, a hostname is required, no embedded credentials.
2. Name blocklist: ``localhost``, ``*.internal``, ``*.local``…
3. DNS resolution: EVERY resolved address must be a public (globally routable)
   IP. Private, loopback, link-local, CGNAT, multicast, reserved and
   unspecified ranges are refused, including IPv4-mapped IPv6 forms.
4. The prober connects to the exact IP that was validated (DNS pinning), so a
   second, malicious DNS answer cannot be swapped in (DNS rebinding).
5. Redirects are never followed automatically: each ``Location`` goes through
   the same checks again.
"""

import ipaddress
import socket
from collections.abc import Callable

import httpx

ALLOWED_SCHEMES = frozenset({"http", "https"})
MAX_URL_LENGTH = 2048
BLOCKED_HOSTNAMES = frozenset({"localhost", "localhost.localdomain", "metadata.google.internal"})
BLOCKED_SUFFIXES = (
    ".localhost",
    ".local",
    ".internal",
    ".localdomain",
    ".home.arpa",
    ".lan",
)
NAT64_PREFIX = ipaddress.ip_network("64:ff9b::/96")

Resolver = Callable[[str, int], list[str]]


class UnsafeURLError(ValueError):
    """The URL is malformed or points to a destination we refuse to contact."""


class DNSResolutionError(UnsafeURLError):
    """The host could not be resolved. Not necessarily malicious, but not reachable either."""


def system_resolver(host: str, port: int) -> list[str]:
    infos = socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)
    return list(dict.fromkeys(str(info[4][0]) for info in infos))


def parse_monitoring_url(raw_url: str) -> httpx.URL:
    """Validate the URL's shape. Does not touch the network."""
    raw_url = raw_url.strip()
    if not raw_url or len(raw_url) > MAX_URL_LENGTH:
        raise UnsafeURLError("A URL deve ter entre 1 e 2048 caracteres.")
    try:
        url = httpx.URL(raw_url)
    except (httpx.InvalidURL, ValueError) as exc:
        raise UnsafeURLError("URL inválida.") from exc

    if url.scheme not in ALLOWED_SCHEMES:
        raise UnsafeURLError("Apenas URLs http:// ou https:// são permitidas.")
    if not url.host:
        raise UnsafeURLError("A URL precisa conter um domínio ou endereço IP.")
    if url.userinfo:
        raise UnsafeURLError("Credenciais embutidas na URL não são permitidas.")

    host = url.host.lower().rstrip(".")
    if host in BLOCKED_HOSTNAMES or host.endswith(BLOCKED_SUFFIXES):
        raise UnsafeURLError("Endereços locais ou internos não podem ser monitorados.")
    if _as_ip(host) is None and "." not in host:
        raise UnsafeURLError("Informe um domínio completo (ex.: api.exemplo.com).")
    return url


def is_public_ip(address: str) -> bool:
    ip = _as_ip(address)
    if ip is None:
        return False
    if isinstance(ip, ipaddress.IPv6Address):
        embedded = ip.ipv4_mapped or ip.sixtofour or (ip.teredo[1] if ip.teredo else None)
        if embedded is None and ip in NAT64_PREFIX:
            embedded = ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF)
        if embedded is not None:
            return is_public_ip(str(embedded))
    return ip.is_global and not ip.is_multicast and not ip.is_reserved


def resolve_public_addresses(url: httpx.URL, resolver: Resolver = system_resolver) -> list[str]:
    """Resolve the URL's host and ensure every address is public. Returns the safe IPs."""
    host = url.host
    port = url.port or (443 if url.scheme == "https" else 80)

    if _as_ip(host) is not None:
        addresses = [host]
    else:
        try:
            addresses = resolver(host, port)
        except (socket.gaierror, UnicodeError, OSError) as exc:
            raise DNSResolutionError(f"Não foi possível resolver o domínio {host}.") from exc
        if not addresses:
            raise DNSResolutionError(f"O domínio {host} não possui endereços.")

    if not all(is_public_ip(address) for address in addresses):
        raise UnsafeURLError("O destino resolve para um endereço privado, local ou reservado.")
    return addresses


def validate_monitoring_url(raw_url: str, resolver: Resolver = system_resolver) -> str:
    """Full validation used when a service is created or updated."""
    url = parse_monitoring_url(raw_url)
    resolve_public_addresses(url, resolver)
    return str(url)


def _as_ip(value: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    try:
        return ipaddress.ip_address(value.strip("[]"))
    except ValueError:
        return None
