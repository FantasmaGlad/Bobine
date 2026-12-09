import unittest
from unittest.mock import patch
from datetime import datetime, timezone

import pytest
from fastapi import HTTPException

from app.database import SessionLocal
from app.models import CourseRating, ImportSource, PlaybackSession, Video
from app.api.routes.metrics import (
    RatingCreate,
    create_course_rating,
    get_hardware_history,
    get_metrics_dashboard,
    list_course_ratings,
)
from app.api.routes.settings.maintenance import get_storage, get_system_usage, purge_logs_manual
from app.hardware.cpu import get_cpu_model_name
from app.hardware.disk import get_storage_model
from app.hardware.gpu import get_gpu_info
from app.hardware.memory import get_ram_info
from app.hardware.power import get_power_watts
from app.hardware.telemetry import get_runtime_info, purge_expired_logs_and_metrics, record_hardware_snapshot
from app.playback.session_tracker import (
    close_playback_session,
    start_playback_session,
    update_playback_session_progress,
)

pytestmark = pytest.mark.usefixtures("own_database")


class TestMetricsFlow(unittest.TestCase):
    def setUp(self):
        with SessionLocal() as db:
            db.query(CourseRating).delete()
            db.query(PlaybackSession).delete()
            db.query(Video).delete()
            db.commit()

            self.video = Video(
                file_path="/media/test_rpm.mp4",
                title="RPM 100",
                program="RPM",
                duration_seconds=3000.0,
                source=ImportSource.upload,
            )
            db.add(self.video)
            db.commit()
            db.refresh(self.video)
            self.video_id = self.video.id

    def test_playback_session_lifecycle_completed(self):
        with SessionLocal() as db:
            sess_id = start_playback_session(
                db, video_id=self.video_id, channel="cable", launch_type="grid", total_duration_seconds=3000.0
            )
            self.assertIsNotNone(sess_id)

            update_playback_session_progress(db, sess_id, 1500.0)
            s = db.query(PlaybackSession).filter(PlaybackSession.id == sess_id).first()
            self.assertEqual(s.duration_played_seconds, 1500.0)
            self.assertFalse(s.completed)

            close_playback_session(db, sess_id, position_seconds=2750.0)
            s = db.query(PlaybackSession).filter(PlaybackSession.id == sess_id).first()
            self.assertTrue(s.completed)
            self.assertIsNotNone(s.ended_at)
            self.assertEqual(s.duration_played_seconds, 2750.0)

    def test_every_metrics_write_tells_the_screens(self):
        with patch("app.metrics.events.ws_manager.broadcast_threadsafe") as broadcast, SessionLocal() as db:
            sess_id = start_playback_session(db, self.video_id, "cable", "grid", 3000.0)
            update_playback_session_progress(db, sess_id, 1000.0)
            update_playback_session_progress(db, sess_id, 2800.0)
            update_playback_session_progress(db, sess_id, 2900.0)
            close_playback_session(db, sess_id, position_seconds=2950.0)
            create_course_rating(RatingCreate(video_id=self.video_id, rating=5, channel="cable", source="grid"), db=db)
        reasons = [call.args[0]["reason"] for call in broadcast.call_args_list]
        self.assertEqual(reasons, ["session_started", "session_completed", "session_closed", "course_rated"])
        self.assertTrue(all(call.args[0]["event"] == "metrics_change" for call in broadcast.call_args_list))

    def test_playback_session_lifecycle_abandoned(self):
        with SessionLocal() as db:
            sess_id = start_playback_session(
                db, video_id=self.video_id, channel="network", launch_type="kiosk", total_duration_seconds=3000.0
            )
            self.assertIsNotNone(sess_id)

            close_playback_session(db, sess_id, position_seconds=600.0)
            s = db.query(PlaybackSession).filter(PlaybackSession.id == sess_id).first()
            self.assertFalse(s.completed)
            self.assertEqual(s.duration_played_seconds, 600.0)

    def test_rating_api_flow(self):
        with SessionLocal() as db:
            r1 = create_course_rating(
                RatingCreate(video_id=self.video_id, rating=5, channel="cable", source="grid"),
                db=db,
            )
            self.assertEqual(r1["rating"], 5)
            self.assertEqual(r1["source"], "grid")

            r2 = create_course_rating(
                RatingCreate(video_id=self.video_id, rating=4, channel="cable", source="cinema"),
                db=db,
            )
            self.assertEqual(r2["rating"], 4)

            with self.assertRaises(HTTPException) as cm:
                create_course_rating(
                    RatingCreate(video_id=99999, rating=5, channel="cable", source="grid"),
                    db=db,
                )
            self.assertEqual(cm.exception.status_code, 404)

            ratings = list_course_ratings(video_id=self.video_id, limit=50, db=db)
            self.assertEqual(len(ratings), 2)

    def test_dashboard_aggregation(self):
        with SessionLocal() as db:
            s1 = start_playback_session(db, self.video_id, "cable", "grid", 3000.0)
            close_playback_session(db, s1, position_seconds=2800.0)

            s2 = start_playback_session(db, self.video_id, "cable", "cinema", 3000.0)
            close_playback_session(db, s2, position_seconds=500.0)

            r = CourseRating(
                video_id=self.video_id,
                rating=5,
                channel="cable",
                source="grid",
                created_at=datetime.now(timezone.utc),
            )
            db.add(r)
            db.commit()

            data = get_metrics_dashboard(period="30d", channel="all", db=db)

        kpis = data["kpis"]
        self.assertEqual(kpis["sessions"]["total"], 2)
        self.assertEqual(kpis["completion"]["completed_sessions"], 1)
        self.assertEqual(kpis["completion"]["rate"], 50.0)
        self.assertEqual(kpis["satisfaction"]["average"], 5.0)
        self.assertEqual(kpis["satisfaction"]["total_count"], 1)
        self.assertEqual(kpis["satisfaction"]["distribution"]["5"], 1)

        self.assertGreater(kpis["broadcast"]["total_seconds"], 3000.0)

        self.assertEqual(len(data["hourly_distribution"]), 24)

        stats = data["course_stats"]
        self.assertGreaterEqual(len(stats), 1)
        rpm = next(c for c in stats if c["video_id"] == self.video_id)
        self.assertEqual(rpm["sessions_count"], 2)
        self.assertEqual(rpm["average_rating"], 5.0)

        hw = data["hardware"]
        self.assertIn("cpu_name", hw)
        self.assertIn("gpu_name", hw)
        self.assertIn("storage_model", hw)
        self.assertIn("ram_model", hw)
        self.assertIn("ram_type", hw)
        self.assertIn("runtime", hw)

    def test_hardware_supervision_endpoints(self):
        d = get_system_usage()
        self.assertIn("cpu_percent", d)
        self.assertIn("cpu_name", d)
        self.assertIn("gpu_name", d)
        self.assertIn("storage_model", d)
        self.assertIn("ram_model", d)
        self.assertIn("ram_type", d)
        self.assertIn("ram_brand", d)
        self.assertIn("ram_freq", d)
        self.assertIn("runtime", d)

        s = get_storage()
        self.assertIn("storage_model", s)
        self.assertIn("used_percent", s)

    def test_system_usage_survives_a_refused_proc_read(self):
        usage = get_system_usage()
        self.assertIn("cpu_percent", usage)
        self.assertIn("memory_total_bytes", usage)
        self.assertIn("memory_used_bytes", usage)
        self.assertIn("memory_percent", usage)
        self.assertIsInstance(usage["cpu_percent"], float)
        self.assertIsInstance(usage["memory_total_bytes"], int)
        self.assertGreater(usage["memory_total_bytes"], 0)

        with patch("psutil.cpu_percent", side_effect=PermissionError(13, "Permission denied: '/proc/stat'")), \
             patch("psutil.virtual_memory", side_effect=PermissionError(13, "Permission denied")):
            fallback_usage = get_system_usage()
            self.assertIn("cpu_percent", fallback_usage)
            self.assertIn("memory_total_bytes", fallback_usage)
            self.assertIn("memory_used_bytes", fallback_usage)
            self.assertIn("memory_percent", fallback_usage)
            self.assertIsInstance(fallback_usage["cpu_percent"], float)
            self.assertIsInstance(fallback_usage["memory_total_bytes"], int)

    def test_hardware_helpers(self):
        cpu = get_cpu_model_name()
        self.assertIsInstance(cpu, str)
        self.assertGreater(len(cpu), 0)

        gpu_name, gpu_pct, gpu_temp = get_gpu_info()
        self.assertIsInstance(gpu_name, str)

        storage = get_storage_model()
        self.assertIsInstance(storage, str)

        ram = get_ram_info()
        self.assertIsInstance(ram, dict)
        self.assertIn("model_label", ram)

        runtime = get_runtime_info()
        self.assertIn("service_uptime_formatted", runtime)

    def test_hardware_history_endpoint(self):
        with SessionLocal() as db:
            from app.models import SystemMetricsHistory
            db.query(SystemMetricsHistory).delete()
            db.commit()

            record_hardware_snapshot(db)

            res = get_hardware_history(metric="cpu", period="1h", db=db)
            self.assertEqual(res["metric"], "cpu")
            self.assertEqual(res["unit"], "%")
            self.assertGreaterEqual(len(res["points"]), 1)
            self.assertIn("current", res)
            self.assertIn("min", res)
            self.assertIn("max", res)
            self.assertIn("avg", res)

    def test_logs_and_metrics_purge(self):
        with SessionLocal() as db:
            purged = purge_expired_logs_and_metrics(db, retention_days=7)
            self.assertIn("purged_logs", purged)
            self.assertIn("purged_metrics", purged)

            manual_res = purge_logs_manual(retention_days=7, db=db)
            self.assertEqual(manual_res["retention_days"], 7)
            self.assertIn("details", manual_res)

    def test_retention_longer_than_the_calendar_purges_nothing(self):
        with SessionLocal() as db:
            for days in (10**7, 10**20):
                self.assertEqual(purge_expired_logs_and_metrics(db, retention_days=days), {"purged_logs": 0, "purged_metrics": 0})
                self.assertEqual(purge_logs_manual(retention_days=days, db=db)["details"], {"purged_logs": 0, "purged_metrics": 0})

    def test_dynamic_metrics_future_extensibility(self):
        with SessionLocal() as db:
            record_hardware_snapshot(db, extra={"fan_rpm": 2400.0, "npu_load_percent": 35.5, "battery_pct": 92.0})

            res_fan = get_hardware_history(metric="fan_rpm", period="1h", db=db)
            self.assertEqual(res_fan["metric"], "fan_rpm")
            self.assertGreaterEqual(len(res_fan["points"]), 1)
            self.assertEqual(res_fan["points"][-1]["value"], 2400.0)

            res_npu = get_hardware_history(metric="npu_load_percent", period="1h", db=db)
            self.assertEqual(res_npu["unit"], "%")
            self.assertEqual(res_npu["points"][-1]["value"], 35.5)

    def test_settings_logs_retention_days_update(self):
        from app.settings.model import SettingsUpdate
        from app.api.routes.settings.values import update_settings, get_settings
        import asyncio

        with SessionLocal() as db:
            res = asyncio.run(update_settings(SettingsUpdate(logs_retention_days=14), db=db))
            self.assertEqual(res["logs_retention_days"], 14)

            settings_res = get_settings(db=db)
            self.assertEqual(settings_res["logs_retention_days"], 14)

            with self.assertRaises(HTTPException) as cm:
                asyncio.run(update_settings(SettingsUpdate(logs_retention_days=0), db=db))
            self.assertEqual(cm.exception.status_code, 422)

            with self.assertRaises(HTTPException) as cm_neg:
                asyncio.run(update_settings(SettingsUpdate(logs_retention_days=-5), db=db))
            self.assertEqual(cm_neg.exception.status_code, 422)

            asyncio.run(update_settings(SettingsUpdate(logs_retention_days=7), db=db))

    def test_power_watts_calculation_and_energy(self):
        from app.hardware.power import update_cumulative_energy, get_cumulative_energy_wh
        p = get_power_watts()
        self.assertIsNotNone(p)
        self.assertGreater(p, 0.0)

        update_cumulative_energy(15.0)
        wh = get_cumulative_energy_wh()
        self.assertIsInstance(wh, float)

    def test_power_watts_multi_os_profiles(self):
        from collections import namedtuple
        from contextlib import ExitStack
        from unittest.mock import patch

        battery = namedtuple("BatteryMock", ["percent", "secsleft", "power_plugged"])
        no_ioreg = {"subprocess.check_output": {"side_effect": Exception("skip ioreg")}}
        cases = [
            ("darwin", None, {"subprocess.check_output": {"side_effect": Exception("no battery")}}, 5.0, 100.0),
            ("darwin", battery(100.0, -2, True), no_ioreg, 7.0, 65.0),
            ("darwin", battery(80.0, 12000, False), no_ioreg, 3.0, 65.0),
            ("win32", None, {}, 20.0, 450.0),
            ("win32", battery(95.0, -2, True), {}, 7.0, 65.0),
            ("win32", battery(50.0, -2, True), {}, 30.0, None),
            ("linux", None, {"glob.glob": {"return_value": []}}, 3.5, 90.0),
        ]
        for platform, sensors, extra, low, high in cases:
            with ExitStack() as stack:
                stack.enter_context(patch("sys.platform", platform))
                stack.enter_context(patch("psutil.sensors_battery", return_value=sensors))
                for target, kwargs in extra.items():
                    stack.enter_context(patch(target, **kwargs))
                w = get_power_watts()
            self.assertIsNotNone(w, platform)
            self.assertGreaterEqual(w, low, platform)
            if high is not None:
                self.assertLessEqual(w, high, platform)
