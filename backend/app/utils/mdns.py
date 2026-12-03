"""Répondeur mDNS embarqué (bibliothèque `zeroconf`), publiant `bobine.local` sur le réseau local."""

import logging
import os
import socket
import threading
import time
from pathlib import Path
from typing import Any

from app import host as host_system
from app.utils.network import primary_lan_ip

logger = logging.getLogger(__name__)

MDNS_HOSTNAME = "bobine"
_MAX_HOST_SUFFIX = 9
_PROBE_TIMEOUT_MS = 1500
_STOP_JOIN_SECONDS = 5.0

_REANNOUNCE_INTERVAL_SECONDS = 5 * 60
_RETRY_DELAYS_SECONDS = (2.0, 5.0, 10.0, 30.0, 60.0)
_AVAHI_SOCKET_PATH = Path("/var/run/avahi-daemon/socket")

_zeroconf = None
_service_info = None
_last_announced_ip: str | None = None
_hostname = MDNS_HOSTNAME
_state_lock = threading.Lock()
_stop_event = threading.Event()
_thread: threading.Thread | None = None
_status: dict[str, Any] = {"state": "pending", "detail": None}


def _set_status(state: str, detail: str | None = None) -> None:
    with _state_lock:
        _status["state"] = state
        _status["detail"] = detail


def get_status() -> dict[str, Any]:
    """État courant du répondeur mDNS — consommé par `GET /api/settings`."""
    with _state_lock:
        return {**_status, "host": f"{_hostname}.local"}


def _query_addresses(zc: Any, name: str) -> set[str]:
    """Sonde de repli (zeroconf sans `AddressResolverIPv4`, 0.39 sur Android) : question A envoyée, réponses lues dans le cache."""
    from zeroconf import DNSOutgoing, DNSQuestion, const

    out = DNSOutgoing(const._FLAGS_QR_QUERY)
    out.add_question(DNSQuestion(name, const._TYPE_A, const._CLASS_IN))
    zc.send(out)
    deadline = time.monotonic() + _PROBE_TIMEOUT_MS / 1000
    while not _stop_event.is_set():
        found = {socket.inet_ntoa(record.address) for record in zc.cache.get_all_by_details(name, const._TYPE_A, const._CLASS_IN)}
        if found or time.monotonic() >= deadline:
            return found
        time.sleep(0.1)
    return set()


def _probe_addresses(zc: Any, host: str) -> set[str]:
    name = f"{host}.local."
    try:
        from zeroconf import AddressResolverIPv4
    except ImportError:
        return _query_addresses(zc, name)
    resolver = AddressResolverIPv4(name)
    if not resolver.request(zc, _PROBE_TIMEOUT_MS):
        return set()
    return set(resolver.parsed_addresses())


def _held_by_other(zc: Any, host: str, own_ip: str) -> bool:
    try:
        addresses = _probe_addresses(zc, host)
    except Exception as exc:
        logger.warning(f"Sonde mDNS de {host}.local en échec, nom considéré libre : {exc}")
        return False
    from app.devices.locality import own_ip_addresses

    return bool(addresses) and not addresses & (own_ip_addresses() | {own_ip})


def _free_hostname(zc: Any, own_ip: str) -> str:
    candidates = [MDNS_HOSTNAME] + [f"{MDNS_HOSTNAME}-{n}" for n in range(2, _MAX_HOST_SUFFIX + 1)]
    for host in candidates:
        if _stop_event.is_set() or not _held_by_other(zc, host, own_ip):
            return host
    return candidates[0]


def _avahi_daemon_active() -> bool:
    try:
        return _AVAHI_SOCKET_PATH.exists()
    except OSError:
        return False


def _disabled_by_environment() -> bool:
    return os.environ.get("BOBINE_MDNS", "").strip().lower() in ("0", "off", "false", "no")


def _should_self_publish() -> bool:
    from app.utils.deployment import get_deployment_profile

    if _disabled_by_environment():
        return False
    if get_deployment_profile() == "linux-desktop" and _avahi_daemon_active():
        return False
    return True


def _local_ip() -> str | None:
    return primary_lan_ip()


def _register_or_update(zc: Any, port: int) -> str:
    global _service_info, _last_announced_ip, _hostname
    from zeroconf import ServiceInfo

    local_ip = _local_ip()
    if not local_ip:
        raise RuntimeError("aucune adresse IP locale résolvable pour le moment")

    with _state_lock:
        already_registered = _service_info is not None
        unchanged = already_registered and local_ip == _last_announced_ip

    if unchanged:
        return local_ip

    host = _hostname if already_registered else _free_hostname(zc, local_ip)
    if _stop_event.is_set():
        return local_ip
    with _state_lock:
        name = _service_info.name if _service_info is not None else "Bobine._http._tcp.local."
    info = ServiceInfo(
        "_http._tcp.local.",
        name,
        addresses=[socket.inet_aton(local_ip)],
        port=port,
        server=f"{host}.local.",
    )
    if already_registered:
        zc.update_service(info)
    else:
        zc.register_service(info, allow_name_change=True)
    with _state_lock:
        _hostname = host
        _service_info = info
        _last_announced_ip = local_ip
    return local_ip


def _run_loop(port: int) -> None:
    global _zeroconf

    try:
        from zeroconf import Zeroconf
    except ImportError:
        logger.warning("Bibliothèque 'zeroconf' absente — bobine.local ne sera pas publié par le backend.")
        _set_status("unavailable", "bibliothèque zeroconf absente")
        return

    zc = None
    attempt = 0
    while not _stop_event.is_set():
        try:
            if zc is None:
                zc = Zeroconf()
                with _state_lock:
                    _zeroconf = zc
            announced_ip = _register_or_update(zc, port)
            platform_label = host_system.display_name()
            if _status.get("state") != "ok":
                logger.info(f"mDNS : '{_hostname}.local' publié ({announced_ip}:{port}, profil {platform_label}).")
            _set_status("ok")
            attempt = 0
            if _stop_event.wait(_REANNOUNCE_INTERVAL_SECONDS):
                break
        except Exception as e:
            _set_status("failed", str(e))
            delay = _RETRY_DELAYS_SECONDS[min(attempt, len(_RETRY_DELAYS_SECONDS) - 1)]
            logger.warning(
                f"Échec de la publication mDNS (tentative {attempt + 1}) : {e!r} — nouvel essai dans {delay:.0f}s."
            )
            attempt += 1
            if _stop_event.wait(delay):
                break


def start_mdns_responder(port: int) -> None:
    """À appeler une fois au démarrage du backend (lifespan)."""
    global _thread
    if not _should_self_publish():
        _set_status("disabled" if _disabled_by_environment() else "external")
        return
    if _thread is not None and _thread.is_alive():
        return
    _stop_event.clear()
    _thread = threading.Thread(target=_run_loop, args=(port,), daemon=True, name="bobine-mdns")
    _thread.start()


def stop_mdns_responder() -> None:
    global _zeroconf, _service_info, _last_announced_ip, _thread, _hostname
    _stop_event.set()
    if _thread is not None:
        _thread.join(timeout=_STOP_JOIN_SECONDS)
    with _state_lock:
        zc, info = _zeroconf, _service_info
        _zeroconf, _service_info, _last_announced_ip, _hostname = None, None, None, MDNS_HOSTNAME
    if zc is not None:
        try:
            if info is not None:
                zc.unregister_service(info)
        except Exception as e:
            logger.warning(f"Échec du retrait de l'annonce mDNS : {e!r}")
        try:
            zc.close()
        except Exception as e:
            logger.warning(f"Échec de l'arrêt propre du répondeur mDNS : {e!r}")
    _thread = None
