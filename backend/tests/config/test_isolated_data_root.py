from pathlib import Path

from app.config import DATA_DIRS, settings
from app.paths import ROOT_DIR


def test_the_suite_never_writes_next_to_the_source_tree():
    paths = [Path(settings.database_url.removeprefix("sqlite:///")), *(Path(getattr(settings, name)) for name in DATA_DIRS)]
    assert [str(path) for path in paths if ROOT_DIR in path.resolve().parents] == []
