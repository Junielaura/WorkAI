import ipaddress
import socket
from typing import Any
from urllib.parse import urlsplit

import httpx

from app.core.config import settings
from app.core.errors import AppError

_ALLOWED_SCHEMES = {"http", "https"}


def _is_blocked_address(ip: str) -> bool:
    address = ipaddress.ip_address(ip)
    return (
        address.is_private
        or address.is_loopback
        or address.is_link_local
        or address.is_reserved
        or address.is_multicast
        or address.is_unspecified
    )


def _validate_target(url: str) -> None:
    """Reject outbound targets that could reach internal networks (SSRF).

    Public hosts are allowed. Private/loopback/link-local addresses are blocked unless
    the host is explicitly allowlisted via ``CONNECTOR_ALLOWED_HOSTS`` or
    ``CONNECTOR_ALLOW_PRIVATE_HOSTS`` is enabled (trusted local setups only).
    """
    parts = urlsplit(url)
    if parts.scheme not in _ALLOWED_SCHEMES:
        raise AppError("Seuls les schémas http et https sont autorisés pour un connecteur.")
    host = parts.hostname
    if not host:
        raise AppError("Hôte invalide dans l'URL du connecteur.")

    allowed_hosts = {item.lower() for item in settings.CONNECTOR_ALLOWED_HOSTS}
    if settings.CONNECTOR_ALLOW_PRIVATE_HOSTS or host.lower() in allowed_hosts:
        return

    try:
        infos = socket.getaddrinfo(host, parts.port or None, proto=socket.IPPROTO_TCP)
    except OSError as exc:
        raise AppError(f"Impossible de résoudre l'hôte du connecteur : {host}") from exc

    for info in infos:
        if _is_blocked_address(info[4][0]):
            raise AppError(
                "Cible non autorisée : le connecteur ne peut pas appeler une adresse "
                "réseau privée, loopback ou réservée."
            )


async def execute_http_connector(
    config: dict[str, Any],
    *,
    timeout: int | None = None,
) -> dict[str, Any]:
    """Execute an HTTP connector and return the response.

    Supported config keys:
    - url (str, required): The target URL.
    - method (str, default "GET"): HTTP method.
    - headers (dict[str, str], optional): Custom headers.
    - body (str | dict[str, Any] | None, optional): Request body.
    - auth_token (str, optional): Bearer token for Authorization header.
    - timeout (int | None, optional): Request timeout in seconds (uses settings default).

    Raises AppError on unsupported targets (SSRF guard), HTTP errors or connection failures.
    """
    url: str = config.get("url") or ""
    if not url:
        raise AppError("URL manquante dans la configuration du connecteur HTTP.")

    _validate_target(url)

    method: str = (config.get("method") or "GET").upper()
    headers: dict[str, str] = config.get("headers") or {}
    body: str | dict[str, Any] | None = config.get("body")
    auth_token: str | None = config.get("auth_token")
    if auth_token:
        headers["Authorization"] = f"Bearer {auth_token}"

    timeout_val: int = timeout or settings.HTTP_CONNECTOR_TIMEOUT

    try:
        with httpx.Client(timeout=timeout_val) as client:
            kwargs: dict[str, Any] = {"headers": headers}
            if isinstance(body, dict):
                kwargs["json"] = body
            elif isinstance(body, str):
                kwargs["content"] = body
            response = client.request(method, url, **kwargs)
            if response.status_code >= 400:
                raise AppError(f"Erreur HTTP {response.status_code}")
            if response.headers.get("content-type", "").startswith("application/json"):
                return response.json()
            return {"status_code": response.status_code, "text": response.text}
    except httpx.HTTPStatusError as exc:
        raise AppError(f"Erreur HTTP {exc.response.status_code}: {exc.response.text}") from exc
    except httpx.RequestError as exc:
        raise AppError(f"Erreur de connexion : {exc}") from exc


__all__ = ["execute_http_connector"]
