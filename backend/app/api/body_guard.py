"""Plafond du corps d'une requête : espace disque libre pour un envoi de fichiers, mémoire pour tout autre corps."""
from __future__ import annotations

import logging
import re
import shutil
import tempfile

from fastapi import HTTPException
from starlette.concurrency import run_in_threadpool
from starlette.routing import compile_path
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.api.contract import IN_MEMORY_BODY_MAX_BYTES, MEBIBYTE
from app.imports.staged_uploads import FREE_SPACE_FACTOR

logger = logging.getLogger(__name__)

_BODYLESS_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
_MULTIPART = "multipart/form-data"

UploadRoutes = list[tuple[str, re.Pattern[str]]]


def upload_routes(schema: dict) -> UploadRoutes:
    """Routes du schéma de l'API qui reçoivent des fichiers : le cadre écrit leur corps sur disque."""
    return [
        (method.upper(), compile_path(path)[0])
        for path, operations in schema.get("paths", {}).items()
        for method, operation in operations.items()
        if isinstance(operation, dict) and _MULTIPART in (operation.get("requestBody") or {}).get("content", {})
    ]


def _too_large_for_memory() -> HTTPException:
    return HTTPException(status_code=413, detail=f"Requête trop volumineuse ({IN_MEMORY_BODY_MAX_BYTES // MEBIBYTE} Mo maximum).")


def _too_large_for_disk() -> HTTPException:
    logger.warning("Envoi refusé : il dépasse l'espace disque libre de %s", tempfile.gettempdir())
    return HTTPException(status_code=507, detail="Espace disque insuffisant sur le serveur.")


class BoundedReceive:
    """Canal de réception qui refuse un corps annoncé ou reçu au-delà de `limit` octets."""

    def __init__(self, receive: Receive, limit: int, declared: int | None, refusal) -> None:
        self.receive = receive
        self.limit = limit
        self.declared = declared
        self.refusal = refusal
        self.seen = 0

    async def __call__(self) -> Message:
        if self.declared is not None and self.declared > self.limit:
            raise self.refusal()
        message = await self.receive()
        if message["type"] == "http.request":
            self.seen += len(message.get("body", b""))
            if self.seen > self.limit:
                raise self.refusal()
        return message


def _header(scope: Scope, name: bytes) -> str:
    return next((value.decode("latin-1") for key, value in scope.get("headers", ()) if key == name), "")


def _declared_length(scope: Scope) -> int | None:
    try:
        return int(_header(scope, b"content-length"))
    except ValueError:
        return None


class RequestBodyGuard:
    """Borne le corps de chaque requête d'écriture avant que le cadre le lise."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app
        self._upload_routes: UploadRoutes | None = None

    async def _receives_files(self, scope: Scope) -> bool:
        if not _header(scope, b"content-type").lower().startswith(_MULTIPART):
            return False
        if self._upload_routes is None:
            self._upload_routes = upload_routes(await run_in_threadpool(scope["app"].openapi))
        return any(method == scope["method"] and pattern.match(scope["path"]) for method, pattern in self._upload_routes)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] in _BODYLESS_METHODS:
            await self.app(scope, receive, send)
            return
        if await self._receives_files(scope):
            limit = int(shutil.disk_usage(tempfile.gettempdir()).free / FREE_SPACE_FACTOR)
            refusal = _too_large_for_disk
        else:
            limit, refusal = IN_MEMORY_BODY_MAX_BYTES, _too_large_for_memory
        await self.app(scope, BoundedReceive(receive, limit, _declared_length(scope), refusal), send)
