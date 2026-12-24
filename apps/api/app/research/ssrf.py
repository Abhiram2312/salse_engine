import ipaddress
import socket
from urllib.parse import urlparse


class SsrfError(RuntimeError):
    pass


BLOCKED_HOSTS = {
    "localhost",
    "localhost.localdomain",
    "metadata.google.internal",
}


def _is_blocked_ip(value: str) -> bool:
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        return False
    return bool(
        address.is_private
        or address.is_loopback
        or address.is_link_local
        or address.is_multicast
        or address.is_reserved
        or address.is_unspecified
    )


def assert_public_url(url: str) -> None:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        raise SsrfError(f"Blocked non-HTTP URL: {url}")
    host = (parsed.hostname or "").lower().rstrip(".")
    if not host:
        raise SsrfError(f"Blocked URL with no host: {url}")
    if host in BLOCKED_HOSTS or host.endswith(".localhost"):
        raise SsrfError(f"Blocked local host: {host}")
    if _is_blocked_ip(host):
        raise SsrfError(f"Blocked private address: {host}")
    try:
        resolved = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80))
    except socket.gaierror as exc:
        raise SsrfError(f"Could not resolve host: {host}") from exc
    for item in resolved:
        address = item[4][0]
        if _is_blocked_ip(address):
            raise SsrfError(f"Blocked host that resolves to a private address: {host}")
