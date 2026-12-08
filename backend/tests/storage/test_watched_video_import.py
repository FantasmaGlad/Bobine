from types import SimpleNamespace

from app.storage.watch import watcher
from app.videos import storyboard


def test_a_video_imported_from_a_watched_folder_gets_its_storyboards(tmp_path, monkeypatch):
    source = tmp_path / "class.mp4"
    source.write_bytes(b"video")
    requested, events = [], []
    monkeypatch.setattr(watcher, "create_job", lambda *args, **kwargs: "job")
    monkeypatch.setattr(watcher, "update_job", lambda *args, **kwargs: None)
    monkeypatch.setattr(watcher, "import_video", lambda *args, **kwargs: SimpleNamespace(id=7))
    monkeypatch.setattr(storyboard, "request_storyboards", lambda: requested.append(True))
    monkeypatch.setattr("app.events.ws_manager.manager.broadcast_threadsafe", events.append)

    watcher.VideoWatchHandler()._safe_import(str(source))

    assert requested == [True]
    assert events == [{"event": "library_change", "reason": "video_imported"}]
