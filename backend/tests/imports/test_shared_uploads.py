import io
import tempfile
from collections import namedtuple
from pathlib import Path

import pytest
from fastapi import HTTPException

from app.imports import import_jobs
from app.imports import staged_uploads
from app.imports.staged_uploads import receive_multiple_uploads, receive_single_upload


class Upload:
    def __init__(self, filename, data=b"x"):
        self.filename = filename
        self.file = io.BytesIO(data)


def test_files_are_kept_under_their_bare_name():
    tmp_dir, paths = receive_multiple_uploads([Upload("a.mp3", b"1"), Upload("../../b.mp3", b"2")], "test_multi_", 1024)
    try:
        assert [Path(p).name for p in paths] == ["a.mp3", "b.mp3"]
        assert all(Path(p).parent == tmp_dir for p in paths)
        assert Path(paths[1]).read_bytes() == b"2"
    finally:
        import shutil

        shutil.rmtree(tmp_dir, ignore_errors=True)


def test_a_failed_reception_is_refused_and_cleaned(monkeypatch, tmp_path):
    made = []
    real = __import__("tempfile").mkdtemp

    def mkdtemp(prefix):
        made.append(Path(real(prefix=prefix, dir=tmp_path)))
        return str(made[-1])

    monkeypatch.setattr("tempfile.mkdtemp", mkdtemp)
    with pytest.raises(HTTPException) as refused:
        receive_multiple_uploads([Upload("a.mp3"), Upload(None)], "test_multi_", 1024)
    assert refused.value.status_code == 422
    assert not made[0].exists()


def test_import_job_reports_success_failure_and_always_cleans(monkeypatch):
    updates, cleaned = [], []
    monkeypatch.setattr(import_jobs, "update_job", lambda job_id, **fields: updates.append(fields))
    import_jobs.run_import_job("j1", "Import", lambda: 7, lambda: cleaned.append(1))
    import_jobs.run_import_job("j2", "Import", lambda: (_ for _ in ()).throw(ValueError("cassé")), lambda: cleaned.append(2))
    assert updates == [{"stage": "done", "result_id": 7}, {"stage": "error", "error": "cassé"}]
    assert cleaned == [1, 2]


def test_a_file_over_the_limit_refuses_the_whole_reception_and_cleans(monkeypatch, tmp_path):
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    with pytest.raises(HTTPException) as refused:
        receive_multiple_uploads([Upload("a.mp3", b"1"), Upload("b.mp3", b"x" * 1025)], "test_multi_", 1024)
    assert refused.value.status_code == 413
    assert list(tmp_path.iterdir()) == []


def test_a_single_upload_larger_than_the_free_space_is_refused_and_cleaned(monkeypatch, tmp_path):
    usage = namedtuple("usage", "total used free")
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    monkeypatch.setattr(staged_uploads.shutil, "disk_usage", lambda path: usage(4096, 2048, 2048))
    with pytest.raises(HTTPException) as refused:
        receive_single_upload(Upload("cours.mp4", b"x" * 2048), None)
    assert refused.value.status_code == 507
    assert refused.value.detail == "Espace disque insuffisant sur le serveur."
    assert list(tmp_path.iterdir()) == []


def test_a_single_upload_within_the_free_space_is_kept(monkeypatch, tmp_path):
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    path, name = receive_single_upload(Upload("cours.mp4", b"video"), None)
    assert name == "cours.mp4" and Path(path).read_bytes() == b"video"
