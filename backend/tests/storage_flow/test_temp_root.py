from pathlib import Path

from app.config import settings


def test_pytest_folders_stay_outside_the_app_data_folder(tmp_path):
    data_root = Path(settings.media_dir).resolve().parent
    assert not tmp_path.resolve().is_relative_to(data_root)
