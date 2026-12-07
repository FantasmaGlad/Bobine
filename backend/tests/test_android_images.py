import shutil
from pathlib import Path

import pytest
from PIL import Image

from app.media.images import android, registry, still_images

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None,
                                  reason="ffmpeg absent")


def test_android_fits_without_enlarging():
    assert android.fitted_size(3000, 2000, (1920, 1080)) == (1620, 1080)
    assert android.fitted_size(500, 900, (800, 800)) == (444, 800)
    assert android.fitted_size(100, 80, (600, 600)) == (100, 80)
    assert android.fitted_size(5000, 1, (600, 600)) == (600, 1)


def test_registry_picks_the_android_codec_on_android():
    assert registry.platform_codec("android") is android
    assert registry.platform_codec("linux-desktop").__name__.endswith(".pillow")


def _sample(tmp_path: Path, name: str, image_format: str) -> Path:
    path = tmp_path / name
    Image.new("RGB", (64, 48), (200, 30, 30)).save(path, image_format)
    return path


@needs_ffmpeg
@pytest.mark.parametrize("name, image_format", [
    ("a.tif", "TIFF"), ("a.tga", "TGA"), ("a.pcx", "PCX"), ("a.ppm", "PPM"), ("a.qoi", "QOI"),
    ("a.sgi", "SGI"), ("a.dds", "DDS"), ("a.jp2", "JPEG2000"), ("a.bmp", "BMP"),
])
def test_still_images_android_cannot_read_become_png(tmp_path, name, image_format):
    source = _sample(tmp_path, name, image_format)
    with still_images.as_png(source) as png:
        with Image.open(png) as converted:
            assert converted.size == (64, 48)
    assert not png.exists()


@needs_ffmpeg
def test_bytes_are_recognised_by_content_and_staged_files_removed(tmp_path):
    data = _sample(tmp_path, "a.tif", "TIFF").read_bytes()
    with still_images.as_png(data) as png:
        assert png is not None and png.stat().st_size > 0
    assert not png.exists()


@needs_ffmpeg
def test_a_video_disguised_as_an_image_is_not_converted(tmp_path):
    import subprocess

    disguised = tmp_path / "clip.png"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=64x48", "-t", "1", "-f", "mp4",
                    str(disguised)], check=True)
    with still_images.as_png(disguised) as png:
        assert png is None


def test_a_missing_ffmpeg_is_logged_and_reported_as_an_unreadable_image(monkeypatch, caplog):
    def refused(source, box):
        raise RuntimeError("unsupported format")

    def no_binary(cmd, timeout):
        raise FileNotFoundError("ffprobe")

    monkeypatch.setattr(android, "_bitmap", refused)
    monkeypatch.setattr(still_images, "run_ffprobe", no_binary)
    with pytest.raises(ValueError, match="image illisible : unsupported format"):
        android.verify(b"II*\x00")
    assert "Conversion ffmpeg d'une image impossible" in caplog.text


def test_content_no_decoder_reads_is_an_unreadable_image(monkeypatch, tmp_path):
    monkeypatch.setattr(android, "_bitmap", lambda source, box: (_ for _ in ()).throw(RuntimeError("unknown")))
    monkeypatch.setattr(still_images, "demuxer", lambda path: None)
    with pytest.raises(ValueError, match="image illisible : unknown"):
        android.fit_jpeg(tmp_path / "x.icns", (600, 600), 85)
