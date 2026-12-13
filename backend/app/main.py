import asyncio
import logging
import logging.handlers
import tempfile
from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import init_db, SessionLocal
from app.playback.manager import get_all_playback_managers
from app.radio.manager import get_all_radio_managers
from app.api.routes import (
    videos, playback, schedule, playlists, backgrounds, audio, audio_playlists,
    radio, radio_playlists, radio_announcements, settings as settings_router, logs, import_jobs,
    updates, metrics, display, outputs, uploads, chapters, devices, diagnostics, storage, health, catalog, signage, visuals, reference, notifications,
)
from app.api.routes.videos.streams import reset_stale_web_rendition_status
from app.api.static_files import mount_static_files
from app.api.body_guard import RequestBodyGuard
from app.database.admission import RequestAdmission
from app.api.errors import install_error_handlers
from app.api.http_compression import (
    ApiCompressionMiddleware,
)
from app.settings import ui_language
from app.settings.model import stored_language
from app.api.network_guard import LocalNetworkGuard
from app.api.origin_guard import SameOriginGuard, dev_origins
from app.api.security_headers import SecurityHeaders
from app.host.deployment import get_deployment_profile, get_profile_handler
from app.network.port import active_port
from app import config_mirror
from app.api.routes import config_files as config_files_router
from app.network import port80
from app.media.sidecar import media_native
from app.media.sidecar.media_sidecar import close_current_media_client
from app.videos.storyboard import request_storyboards
from app.updates.orchestrator import load_persisted_state_at_startup
from app.host.version import get_app_version
from app.scheduling.jobs import start_scheduler, stop_scheduler
from app.scheduling.radio import autostart_default_radio_playlist
from app.scheduling.resume import cancel_pending_resume, resume_running_schedules
from app.imports.media.reconcile import reconcile_orphaned_media
from app.network.mdns import start_mdns_responder, stop_mdns_responder
from app.radio.announcement_scheduler import (
    start_radio_announcement_scheduler,
    stop_radio_announcement_scheduler,
)
from app.radio.sound import load_all_sounds_into_managers
from app.media.video_sound import load_all_video_sounds_into_managers
from app.radio.mix import load_all_mixes_into_managers
from app.devices.routing import load_routes_into_managers
from app.storage.watch.watcher import start_watcher, stop_watcher
from app.events.ws_manager import manager as ws_manager
from app.devices.service import service as devices_service
from app.inputs import native_watch as native_inputs
from app.storage.service import service as storage_service



settings.technical_log_path.parent.mkdir(parents=True, exist_ok=True)

_upload_tmp_dir = Path(settings.media_dir).parent / "tmp"
_upload_tmp_dir.mkdir(parents=True, exist_ok=True)
tempfile.tempdir = str(_upload_tmp_dir)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.handlers.RotatingFileHandler(
            settings.technical_log_path, maxBytes=5 * 1024 * 1024, backupCount=5, encoding="utf-8"
        ),
    ],
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    ws_manager.bind_loop(asyncio.get_running_loop())
    init_db()
    with SessionLocal() as language_db:
        ui_language.set_served(stored_language(language_db))
    load_persisted_state_at_startup()
    from app.imports.staging.cleanup import purge_stale
    purge_stale()
    reset_stale_web_rendition_status()
    reconcile_orphaned_media()
    await storage_service.start()
    start_watcher()
    start_scheduler()
    start_mdns_responder(active_port())
    if get_profile_handler().tries_port80_redirect():
        await port80.start(active_port())
    config_mirror.schedule_mirror()
    with SessionLocal() as sound_db:
        load_all_sounds_into_managers(sound_db)
        load_all_video_sounds_into_managers(sound_db)
        load_all_mixes_into_managers(sound_db)
        load_routes_into_managers(sound_db)
        media_native.load_from_database(sound_db)
    await autostart_default_radio_playlist()
    await resume_running_schedules()
    for playback_manager in get_all_playback_managers().values():
        playback_manager.start_position_broadcast_loop()
    for radio_manager in get_all_radio_managers().values():
        radio_manager.start_position_broadcast_loop()
    start_radio_announcement_scheduler()
    request_storyboards()
    await devices_service.start()
    native_inputs.start(get_deployment_profile(), ws_manager.broadcast_local_threadsafe)
    yield
    native_inputs.stop()
    cancel_pending_resume()
    stop_scheduler()
    stop_watcher()
    for playback_manager in get_all_playback_managers().values():
        playback_manager.stop_position_broadcast_loop()
    for radio_manager in get_all_radio_managers().values():
        radio_manager.stop_position_broadcast_loop()
    await stop_radio_announcement_scheduler()
    await devices_service.stop()
    await storage_service.stop()
    stop_mdns_responder()
    await port80.stop()
    close_current_media_client()


app = FastAPI(title="Bobine", version=get_app_version(), lifespan=lifespan, openapi_url=None)
install_error_handlers(app)

app.add_middleware(RequestAdmission)
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(dev_origins()),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
)
app.add_middleware(RequestBodyGuard)
app.add_middleware(SameOriginGuard, allowed_origins=dev_origins())
app.add_middleware(config_mirror.ConfigMirrorTrigger)
app.add_middleware(ApiCompressionMiddleware)
app.add_middleware(SecurityHeaders)
app.add_middleware(LocalNetworkGuard)

app.include_router(videos.router)
app.include_router(chapters.router)
app.include_router(playback.router)
app.include_router(playlists.router)
app.include_router(schedule.router)
app.include_router(backgrounds.router)
app.include_router(visuals.router)
app.include_router(audio.router)
app.include_router(audio_playlists.router)
app.include_router(radio.router)
app.include_router(radio_playlists.router)
app.include_router(radio_announcements.router)
app.include_router(settings_router.router)
app.include_router(display.router)
app.include_router(logs.router)
app.include_router(notifications.router)
app.include_router(import_jobs.router)
app.include_router(uploads.router)
app.include_router(diagnostics.router)
app.include_router(updates.router)
app.include_router(metrics.router)
app.include_router(devices.router)
app.include_router(storage.router)
app.include_router(config_files_router.router)
app.include_router(outputs.router)
app.include_router(health.router)
app.include_router(reference.router)
app.include_router(catalog.router)
app.include_router(signage.router)

mount_static_files(app)
