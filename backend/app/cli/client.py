"""Client HTTP de l'API locale : requêtes, envois et téléchargements, port et délai par défaut."""

from __future__ import annotations

import argparse
import http.client
import json
import mimetypes
import os
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Any

from app.api.contract import DEFAULT_PORT
from .core import _REFUSAL_STATUSES, DEFAULT_TIMEOUT, EXIT_ERROR, EXIT_NOT_FOUND, EXIT_REFUSED, EXIT_UNREACHABLE, EXIT_USAGE, CliError, Output


def _structured_message(detail: dict[str, Any], status: int) -> str:
    message = detail.get("message") or detail.get("code") or f"response {status}"
    if detail.get("allowed"):
        message += " Allowed: " + ", ".join(map(str, detail["allowed"]))
    errors = [e for e in detail.get("errors") or [] if isinstance(e, str)]
    return message + "\n" + "\n".join(f"  - {e}" for e in errors) if errors else message


def _refusal_message(detail: Any, status: int) -> str:
    if isinstance(detail, dict):
        return _structured_message(detail, status)
    if isinstance(detail, list):
        return " ; ".join(str(item.get("msg", item)) if isinstance(item, dict) else str(item) for item in detail)
    return str(detail) if detail else f"response {status}"


def _exit_code(status: int) -> int:
    if status == 404:
        return EXIT_NOT_FOUND
    if status in _REFUSAL_STATUSES:
        return EXIT_REFUSED
    return EXIT_USAGE if status in (400, 422) else EXIT_ERROR


class Client:
    def __init__(self, host: str, port: int, out: Output, timeout: float = DEFAULT_TIMEOUT) -> None:
        self.base = f"http://{host}:{port}"
        self.out, self.timeout = out, timeout

    def request(
        self, method: str, path: str, *, query: dict | None = None, body: Any = None,
        accept_status: frozenset[int] = frozenset(), text: bool = False,
    ) -> Any:
        url = self.base + path + (f"?{urllib.parse.urlencode({k: v for k, v in query.items() if v is not None}, doseq=True)}" if query else "")
        data = json.dumps(body).encode("utf-8") if body is not None else None
        self.out.log(1, f"{method} {url}")
        if data is not None:
            self.out.log(2, f"> {data.decode('utf-8')}")
        started = time.monotonic()
        try:
            req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json"} if data else {})
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                raw = resp.read()
                status = resp.status
        except urllib.error.HTTPError as exc:
            raw, status = exc.read(), exc.code
        except (urllib.error.URLError, OSError, http.client.HTTPException, ValueError) as exc:
            raise CliError(f"Bobine unreachable at {self.base} ({getattr(exc, 'reason', exc)}).", EXIT_UNREACHABLE) from exc
        self.out.log(2, f"< {status} in {1000 * (time.monotonic() - started):.0f} ms: {raw[:2000].decode('utf-8', 'replace')}")
        if text and status < 400:
            return raw.decode("utf-8", "replace")
        return self._interpret(status, raw, url, accept_status)

    def _interpret(self, status: int, raw: bytes, url: str, accept_status: frozenset[int] = frozenset()) -> Any:
        try:
            payload = json.loads(raw) if raw else None
        except ValueError:
            payload = raw.decode("utf-8", "replace")
        if status >= 400 and status not in accept_status:
            detail = payload.get("detail") if isinstance(payload, dict) else payload
            raise CliError(f"Refused ({status}): {_refusal_message(detail, status)}", _exit_code(status), payload)
        if payload is not None and not isinstance(payload, (dict, list)):
            raise CliError(f"non-JSON response ({status}) from {url}: {raw[:200]!r}", EXIT_ERROR, payload)
        return payload

    def upload(self, path: str, files: list[tuple[str, Path]], fields: dict[str, str] | None = None, method: str = "POST") -> Any:
        """Envoie des fichiers en multipart sans les charger en mémoire (une vidéo peut peser plusieurs Gio)."""
        boundary = "bobine" + uuid.uuid4().hex
        parts: list[bytes | Path] = []
        for name, value in (fields or {}).items():
            parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode("utf-8"))
        for name, file in files:
            kind = mimetypes.guess_type(file.name)[0] or "application/octet-stream"
            filename = "".join(
                "_" if ch in '"\\\r\n' or ord(ch) < 32 or ord(ch) == 127 else ch
                for ch in file.name
            )
            parts.append((f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"; filename="{filename}"\r\n'
                          f"Content-Type: {kind}\r\n\r\n").encode("utf-8"))
            parts.append(file)
            parts.append(b"\r\n")
        parts.append(f"--{boundary}--\r\n".encode("utf-8"))
        try:
            length = sum(len(part) if isinstance(part, bytes) else part.stat().st_size for part in parts)
        except OSError as exc:
            raise CliError(f"unreadable file: {exc}", EXIT_USAGE) from exc
        url = self.base + path
        self.out.log(1, f"{method} {url} ({len(files)} file(s), {length} bytes)")
        parsed = urllib.parse.urlsplit(url)
        connection = http.client.HTTPConnection(parsed.hostname, parsed.port, timeout=self.timeout)
        try:
            connection.putrequest(method, parsed.path)
            connection.putheader("Content-Type", f"multipart/form-data; boundary={boundary}")
            connection.putheader("Content-Length", str(length))
            connection.endheaders()
            for part in parts:
                if isinstance(part, bytes):
                    connection.send(part)
                else:
                    with part.open("rb") as handle:
                        while chunk := handle.read(1 << 20):
                            connection.send(chunk)
            response = connection.getresponse()
            raw, status = response.read(), response.status
        except (OSError, http.client.HTTPException) as exc:
            raise CliError(f"Bobine unreachable at {self.base} ({getattr(exc, 'reason', exc)}).", EXIT_UNREACHABLE) from exc
        finally:
            connection.close()
        return self._interpret(status, raw, url)

    def download(self, path: str, destination: Path) -> int:
        """Enregistre une réponse binaire (sauvegarde) dans `destination` ; renvoie sa taille."""
        url = self.base + path
        self.out.log(1, f"GET {url}")
        try:
            with urllib.request.urlopen(urllib.request.Request(url), timeout=self.timeout) as response:
                with destination.open("xb") as handle:
                    size = 0
                    while chunk := response.read(1 << 20):
                        handle.write(chunk)
                        size += len(chunk)
            return size
        except urllib.error.HTTPError as exc:
            self._interpret(exc.code, exc.read(), url)
            raise CliError(f"response {exc.code} from {url}", EXIT_ERROR) from exc
        except FileExistsError as exc:
            raise CliError(f"{destination} already exists: choose another name (nothing is overwritten).", EXIT_USAGE) from exc
        except (urllib.error.URLError, OSError, http.client.HTTPException) as exc:
            destination.unlink(missing_ok=True)
            raise CliError(f"Bobine unreachable at {self.base} ({getattr(exc, 'reason', exc)}).", EXIT_UNREACHABLE) from exc


def local_version() -> str:
    try:
        from app.host.version import get_app_version

        return get_app_version()
    except Exception:
        return "unknown"


def _timeout(args: argparse.Namespace) -> float:
    raw = args.timeout if args.timeout is not None else os.environ.get("BOBINE_TIMEOUT")
    try:
        value = float(raw) if raw not in (None, "") else DEFAULT_TIMEOUT
    except ValueError:
        raise CliError(f"invalid timeout: {raw!r} (seconds, for example 10).", EXIT_USAGE) from None
    if not 0 < value <= 3600:
        raise CliError(f"invalid timeout: {value:g} (between 0 and 3600 seconds).", EXIT_USAGE)
    return value


def _default_port() -> int:
    raw = os.environ.get("BOBINE_PORT")
    if raw:
        try:
            port = int(raw)
        except ValueError as exc:
            raise CliError(f"invalid BOBINE_PORT: {raw!r} (integer expected).", EXIT_USAGE) from exc
        if not 1 <= port <= 65535:
            raise CliError(f"BOBINE_PORT out of range: {port} (1 to 65535).", EXIT_USAGE)
        return port
    try:
        from app.network.port import current_port

        return current_port()
    except Exception:
        return DEFAULT_PORT
