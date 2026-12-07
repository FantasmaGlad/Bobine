import logging
from pathlib import Path
try:
    from watchdog.observers import Observer
    from watchdog.events import FileSystemEventHandler
except ImportError:
    from app.storage.watch._polling_observer import PollingObserver as Observer, FileSystemEventHandler

from app.config import settings
from app.models import ImportSource
from app.imports.media.video import import_video
from app.imports.media.staging import wait_for_file_to_copy
from app.imports.media.formats import SUPPORTED_EXTENSIONS, BACKGROUND_SUPPORTED_EXTENSIONS
from app.imports.audio_importer import import_audio_course_from_watched_folder, wait_for_folder_to_stabilize
from app.radio.importer import import_radio_track_from_watched_file
from app.radio.track_files import AUDIO_EXTENSIONS as RADIO_AUDIO_EXTENSIONS
from app.utils.executors import MediaPriority, io_executor as _io_executor, media_executor
from app.imports.import_jobs import create_job, update_job
from app.events.ws_manager import manager as ws_manager

logger = logging.getLogger(__name__)


class _BaseWatchHandler(FileSystemEventHandler):

    supported_extensions: set[str] = set()
    kind_label = "fichier"

    def _schedule(self, file_path: str) -> None:
        media_executor.submit(MediaPriority.IMPORT, self._safe_import, file_path)

    def on_created(self, event):
        if event.is_directory:
            return
        self._process_file(event.src_path)

    def on_moved(self, event):
        if event.is_directory:
            return
        self._process_file(event.dest_path)

    def _process_file(self, file_path: str):
        path = Path(file_path)
        ext = path.suffix.lower()

        if path.name.startswith(".") or ext not in self.supported_extensions:
            return

        logger.info(f"Watcher : {self.kind_label} détecté dans le dossier surveillé : {path.name}")
        self._schedule(str(path))

    def _safe_import(self, file_path: str):
        raise NotImplementedError


class VideoWatchHandler(_BaseWatchHandler):
    supported_extensions = SUPPORTED_EXTENSIONS
    kind_label = "Cours"

    def _safe_import(self, file_path: str):
        path = Path(file_path)
        if not path.exists():
            return
        job_id = create_job("video", path.name, source="watched_folder")
        try:
            logger.info(f"Watcher : Lancement de l'import pour {path.name}")
            video = import_video(file_path, path.name, ImportSource.watched_folder, job_id=job_id)
            ws_manager.broadcast_threadsafe({"event": "library_change", "reason": "video_imported"})
            update_job(job_id, stage="done", result_id=video.id)
        except Exception as e:
            logger.error(f"Watcher : Échec de l'import automatique pour {path.name} : {e}")
            update_job(job_id, stage="error", error=str(e))


class AssetWatchHandler(_BaseWatchHandler):
    supported_extensions = BACKGROUND_SUPPORTED_EXTENSIONS

    def __init__(self, collection):
        super().__init__()
        self.collection = collection
        self.kind_label = collection.label

    def _safe_import(self, file_path: str):
        from app.media_assets.importer import import_asset

        path = Path(file_path)
        if not path.exists():
            return
        job_id = create_job(self.collection.job_kind, path.name, source="watched_folder")
        try:
            logger.info("Watcher : import %s de %s", self.collection.key, path.name)
            asset = import_asset(self.collection, file_path, path.name, ImportSource.watched_folder, job_id=job_id)
            update_job(job_id, stage="done", result_id=asset.id)
        except Exception as e:
            logger.error("Watcher : échec de l'import %s de %s : %s", self.collection.key, path.name, e)
            update_job(job_id, stage="error", error=str(e))


class AudioCourseWatchHandler(FileSystemEventHandler):
    """Cas particulier : un cours audio est un GROUPE de fichiers, pas un fichier unique."""

    def on_created(self, event):
        if not event.is_directory:
            return
        self._process_folder(event.src_path)

    def on_moved(self, event):
        if not event.is_directory:
            return
        self._process_folder(event.dest_path)

    def _process_folder(self, dir_path: str):
        path = Path(dir_path)
        if path.name.startswith("."):
            return
        logger.info(f"Watcher : Dossier de cours audio détecté : {path.name}")
        _io_executor.submit(self._safe_import, str(path))

    def _safe_import(self, dir_path: str):
        path = Path(dir_path)
        if not path.exists():
            return
        if not wait_for_folder_to_stabilize(dir_path):
            logger.error(f"Watcher : Le dossier de cours audio {path.name} ne s'est pas stabilisé à temps.")
            return
        job_id = create_job("audio", path.name, source="watched_folder")
        try:
            logger.info(f"Watcher : Lancement de l'import du cours audio {path.name}")
            course = import_audio_course_from_watched_folder(dir_path, job_id=job_id)
            update_job(job_id, stage="done", result_id=course.id)
        except Exception as e:
            logger.error(f"Watcher : Échec de l'import automatique du cours audio {path.name} : {e}")
            update_job(job_id, stage="error", error=str(e))


class RadioTrackWatchHandler(_BaseWatchHandler):
    """Module Radio : contrairement aux cours audio coach (un sous-dossier = un cours), chaque fichier musical déposé devient un morceau indépendant."""

    supported_extensions = RADIO_AUDIO_EXTENSIONS
    kind_label = "Morceau radio"

    def _schedule(self, file_path: str) -> None:
        _io_executor.submit(self._safe_import, file_path)

    def _safe_import(self, file_path: str):
        path = Path(file_path)
        if not path.exists():
            return
        if not wait_for_file_to_copy(file_path):
            logger.error(f"Watcher : Le morceau radio {path.name} ne s'est pas stabilisé à temps.")
            return
        job_id = create_job("radio", path.name, source="watched_folder")
        try:
            logger.info(f"Watcher : Lancement de l'import du morceau radio {path.name}")
            tracks = import_radio_track_from_watched_file(file_path, job_id=job_id)
            update_job(job_id, stage="done", result_id=tracks[0].id if tracks else None)
        except Exception as e:
            logger.error(f"Watcher : Échec de l'import automatique du morceau radio {path.name} : {e}")
            update_job(job_id, stage="error", error=str(e))


_observer = None


def start_watcher():
    global _observer
    _observer = Observer()

    from app.media_assets.registry import COLLECTIONS

    for watch_dir, handler in (
        (settings.watch_dir, VideoWatchHandler()),
        *((collection.watch_directory(), AssetWatchHandler(collection)) for collection in COLLECTIONS),
        (settings.audio_watch_dir, AudioCourseWatchHandler()),
        (settings.radio_watch_dir, RadioTrackWatchHandler()),
    ):
        watch_path = Path(watch_dir)
        watch_path.mkdir(parents=True, exist_ok=True)
        logger.info(f"Watcher : Initialisation sur {watch_path.resolve()}")
        _observer.schedule(handler, str(watch_path), recursive=False)

    _observer.start()


def stop_watcher():
    global _observer
    if _observer:
        logger.info("Watcher : Arrêt de l'observateur...")
        _observer.stop()
        _observer.join()
        _observer = None

