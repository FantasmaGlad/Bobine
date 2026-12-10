"""Refusal of requests sent by a web page of another origin."""
from __future__ import annotations

import ipaddress
import os
import socket
from collections.abc import Iterable
from urllib.parse import urlsplit

from starlette.types import ASGIApp, Receive, Scope, Send

from app.api.errors import send_forbidden

DEFAULT_DEV_ORIGINS = ("http://localhost:3000", "http://127.0.0.1:3000")
_SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
_DEFAULT_PORTS = {"http": 80, "https": 443, "ws": 80, "wss": 443}
_PRIVATE_SUFFIXES = (".local", ".localhost", ".internal", ".home.arpa", ".test", ".lan", ".home", ".localdomain", ".ts.net")


def dev_origins() -> tuple[str, ...]:
    """Third-party origins admitted: `BOBINE_DEV_ORIGINS` (comma-separated list), otherwise the development server."""
    raw = os.environ.get("BOBINE_DEV_ORIGINS")
    if raw is None:
        return DEFAULT_DEV_ORIGINS
    return tuple(origin.strip().rstrip("/") for origin in raw.split(",") if origin.strip())


def allowed_host_names() -> frozenset[str]:
    """Name of the machine and names declared in `BOBINE_ALLOWED_HOSTS` (comma-separated list)."""
    names = {socket.gethostname()}
    names.update(os.environ.get("BOBINE_ALLOWED_HOSTS", "").split(","))
    return frozenset(name.strip().lower().rstrip(".") for name in names if name and name.strip())


def is_trusted_host_name(hostname: str, extra_names: frozenset[str] = frozenset()) -> bool:
    """True when `hostname` cannot be a DNS rebinding name."""
    name = hostname.lower().rstrip(".")
    try:
        ipaddress.ip_address(name.strip("[]"))
        return True
    except ValueError:
        pass
    return "." not in name or name == "localhost" or name.endswith(_PRIVATE_SUFFIXES) or name in extra_names


def _host_port(netloc: str, scheme: str) -> tuple[str, int] | None:
    try:
        parts = urlsplit(f"//{netloc}")
        port = parts.port
    except ValueError:
        return None
    if not parts.hostname:
        return None
    return parts.hostname.lower(), port or _DEFAULT_PORTS.get(scheme, 80)


def is_same_origin(origin: str, host_header: str, scheme: str) -> bool:
    """True when `origin` names the server reached by this request (same host and same port)."""
    try:
        parts = urlsplit(origin)
    except ValueError:
        return False
    if parts.scheme not in ("http", "https") or not parts.netloc:
        return False
    origin_hp = _host_port(parts.netloc, parts.scheme)
    request_hp = _host_port(host_header, "https" if scheme in ("https", "wss") else "http")
    return origin_hp is not None and origin_hp == request_hp


class SameOriginGuard:
    """Refuse (403, or close 1008 for a WebSocket) any unknown host, and any write or WebSocket from a foreign origin."""

    def __init__(self, app: ASGIApp, *, allowed_origins: Iterable[str] = ()) -> None:
        self.app = app
        self.allowed_origins = frozenset(origin.rstrip("/") for origin in allowed_origins)
        self.allowed_names = allowed_host_names()

    def _is_trusted_host(self, headers: dict[str, str]) -> bool:
        host = headers.get("host")
        if not host:
            return True
        request_hp = _host_port(host, "http")
        return request_hp is not None and is_trusted_host_name(request_hp[0], self.allowed_names)

    def _is_allowed(self, headers: dict[str, str], scheme: str) -> bool:
        origin = headers.get("origin")
        if origin is None:
            return True
        if origin.rstrip("/") in self.allowed_origins:
            return True
        return is_same_origin(origin, headers.get("host", ""), scheme)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return
        headers = {key.decode("latin-1"): value.decode("latin-1") for key, value in scope.get("headers", ())}
        allowed = self._is_trusted_host(headers)
        if allowed and (scope["type"] == "websocket" or scope.get("method", "GET") not in _SAFE_METHODS):
            allowed = self._is_allowed(headers, scope.get("scheme", "http"))
        if allowed:
            await self.app(scope, receive, send)
        elif scope["type"] == "websocket":
            await send({"type": "websocket.close", "code": 1008})
        else:
            await send_forbidden(send, "cross_origin", "Requête refusée : elle vient d'une page web d'une autre origine, ou d'un nom d'hôte inconnu (à déclarer dans BOBINE_ALLOWED_HOSTS).")
