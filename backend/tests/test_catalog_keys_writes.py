import re
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app"
MODELS = "Video|Playlist|AudioCourse|AudioPlaylist|Background|RadioTrack|RadioPlaylist|model"
FIELDS = re.compile(r"[\"'.](title|name|program|artist)\b")
BULK = re.compile(rf"query\((?:{MODELS})\b[^\n]*\.update\(\s*\{{[^}}]*\}}|\bupdate\((?:{MODELS})\)[^\n]*|bulk_update_mappings\([^\n]*")


def test_catalog_fields_are_only_written_through_the_orm():
    offenders = [
        f"{path.relative_to(APP)}: {match.group(0)[:80]}"
        for path in APP.rglob("*.py")
        for match in BULK.finditer(path.read_text(encoding="utf-8"))
        if FIELDS.search(match.group(0))
    ]
    assert offenders == []


def test_the_guard_sees_a_bulk_rename():
    sample = 'db.query(Video).filter(Video.id == 1).update({"title": "x"})'
    assert BULK.search(sample) and FIELDS.search(BULK.search(sample).group(0))
