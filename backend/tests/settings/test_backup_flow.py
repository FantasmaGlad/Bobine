import io
import json
import threading
import unittest
import zipfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException, UploadFile

from app.config import DATA_DIRS, settings
from app.database import init_db, SessionLocal
from app.models import Video, ImportSource
from app.api.routes.settings.backup import ResetDataRequest, export_backup, restore_backup, reset_data_system
from app.host.version import get_app_version
from app.utils.executors import MediaPriority, media_executor

pytestmark = pytest.mark.usefixtures("own_database")


class TestBackupFlow(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        init_db()
        db = SessionLocal()
        try:
            db.query(Video).delete()
            test_video = Video(
                title="Course Test 1",
                file_path=str(Path(settings.media_dir) / "course1.mp4"),
                duration_seconds=120.0,
                source=ImportSource.upload,
            )
            db.add(test_video)
            db.commit()
        finally:
            db.close()

        media_path = Path(settings.media_dir)
        media_path.mkdir(parents=True, exist_ok=True)
        (media_path / "course1.mp4").write_bytes(b"dummy video data")

    def hold_media_work(self):
        release, started = threading.Event(), threading.Event()

        def work() -> None:
            started.set()
            release.wait(10)

        future = media_executor.submit(MediaPriority.IMPORT, work)
        self.assertTrue(started.wait(10))
        self.addCleanup(future.result, 10)
        self.addCleanup(release.set)

    def video_count(self) -> int:
        db = SessionLocal()
        try:
            return db.query(Video).count()
        finally:
            db.close()

    def test_export_backup(self):
        response = export_backup()
        self.assertEqual(response.media_type, "application/zip")
        self.assertIn("attachment; filename=", response.headers.get("Content-Disposition", ""))

        buf = io.BytesIO(response.body)
        self.assertTrue(zipfile.is_zipfile(buf))
        with zipfile.ZipFile(buf, "r") as zf:
            namelist = zf.namelist()
            self.assertIn("manifest.json", namelist)
            self.assertIn("database.db", namelist)

            manifest_data = json.loads(zf.read("manifest.json").decode("utf-8"))
            self.assertEqual(manifest_data["app"], "Bobine")
            self.assertEqual(manifest_data["version"], get_app_version())

            db_data = zf.read("database.db")
            self.assertTrue(db_data.startswith(b"SQLite format 3\x00"))

    async def test_restore_backup_invalid_file(self):
        upload = UploadFile(filename="corrupt.zip", file=io.BytesIO(b"not a zip file"))
        with self.assertRaises(HTTPException) as ctx:
            await restore_backup(file=upload, db=MagicMock())
        self.assertEqual(ctx.exception.status_code, 422)

        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("manifest.json", "{}")
        buf.seek(0)
        upload = UploadFile(filename="missing_db.zip", file=buf)
        with self.assertRaises(HTTPException) as ctx:
            await restore_backup(file=upload, db=MagicMock())
        self.assertEqual(ctx.exception.status_code, 422)
        self.assertIn("database.db manquant", ctx.exception.detail)

        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("database.db", "not a sqlite database")
        buf.seek(0)
        upload = UploadFile(filename="fake_db.zip", file=buf)
        with self.assertRaises(HTTPException) as ctx:
            await restore_backup(file=upload, db=MagicMock())
        self.assertEqual(ctx.exception.status_code, 422)
        self.assertIn("pas une base SQLite valide", ctx.exception.detail)

    async def test_restore_backup_success(self):
        export_resp = export_backup()
        backup_bytes = export_resp.body

        db = SessionLocal()
        try:
            db.add(Video(
                title="Should Disappear",
                file_path=str(Path(settings.media_dir) / "disappear.mp4"),
                duration_seconds=60.0,
                source=ImportSource.upload,
            ))
            db.commit()
            self.assertEqual(db.query(Video).count(), 2)
        finally:
            db.close()

        upload = UploadFile(filename="valid_backup.zip", file=io.BytesIO(backup_bytes))
        mock_bg = MagicMock()
        with patch("app.api.routes.settings.backup._run_restore_restart"):
            result = await restore_backup(file=upload, background_tasks=mock_bg, db=MagicMock())
            self.assertEqual(result["status"], "ok")

        db = SessionLocal()
        try:
            videos = db.query(Video).all()
            self.assertEqual(len(videos), 1)
            self.assertEqual(videos[0].title, "Course Test 1")
        finally:
            db.close()

        db_path = Path(settings.database_url.replace("sqlite:///", ""))
        self.assertTrue(db_path.with_suffix(".db.bak").exists())


    async def test_reset_data_confirmation_required(self):
        with self.assertRaises(HTTPException) as ctx:
            await reset_data_system(ResetDataRequest(confirm="OUI"), MagicMock())
        self.assertEqual(ctx.exception.status_code, 422)
        self.assertIn("REINITIALISER", ctx.exception.detail)

    async def test_reset_data_success(self):
        media_file = Path(settings.media_dir) / "course1.mp4"
        self.assertTrue(media_file.exists())

        mock_bg = MagicMock()
        with patch("app.api.routes.settings.backup._run_reset_data_restart"):
            res = await reset_data_system(ResetDataRequest(confirm="reinitialiser"), mock_bg)
            self.assertIn("Remise à zéro des données effectuée", res["message"])

        self.assertFalse(media_file.exists())
        self.assertTrue(Path(settings.media_dir).exists())

        db = SessionLocal()
        try:
            self.assertEqual(db.query(Video).count(), 0)
        finally:
            db.close()

    async def test_reset_data_empties_every_data_folder(self):
        kept = []
        for name in DATA_DIRS:
            folder = Path(getattr(settings, name))
            folder.mkdir(parents=True, exist_ok=True)
            (folder / "left.bin").write_bytes(b"x")
            kept.append(folder / "left.bin")

        with patch("app.api.routes.settings.backup._run_reset_data_restart"):
            await reset_data_system(ResetDataRequest(confirm="reinitialiser"), MagicMock())

        self.assertEqual([str(path) for path in kept if path.exists()], [])

    async def test_reset_data_refused_while_media_work_runs(self):
        self.hold_media_work()
        mock_bg = MagicMock()

        with self.assertRaises(HTTPException) as ctx:
            await reset_data_system(ResetDataRequest(confirm="reinitialiser"), mock_bg)

        self.assertEqual(ctx.exception.status_code, 409)
        self.assertTrue((Path(settings.media_dir) / "course1.mp4").exists())
        self.assertEqual(self.video_count(), 1)
        mock_bg.add_task.assert_not_called()

    async def test_restore_backup_refused_while_media_work_runs(self):
        backup_bytes = export_backup().body
        db = SessionLocal()
        try:
            db.add(Video(title="Kept", file_path=str(Path(settings.media_dir) / "kept.mp4"), duration_seconds=60.0, source=ImportSource.upload))
            db.commit()
        finally:
            db.close()
        self.hold_media_work()
        mock_bg = MagicMock()

        with self.assertRaises(HTTPException) as ctx:
            await restore_backup(file=UploadFile(filename="backup.zip", file=io.BytesIO(backup_bytes)), background_tasks=mock_bg, db=MagicMock())

        self.assertEqual(ctx.exception.status_code, 409)
        self.assertEqual(self.video_count(), 2)
        mock_bg.add_task.assert_not_called()
