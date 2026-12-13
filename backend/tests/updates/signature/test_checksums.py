import pytest

from app.updates.signature.checksums import ChecksumsError, parse_sha256sums

DIGEST = "a" * 64


def test_text_and_binary_mode_lines_are_read():
    assert parse_sha256sums(f"{DIGEST}  Bobine-7.1.0.apk\n{'b' * 64} *install.ps1\n") == {
        "Bobine-7.1.0.apk": DIGEST, "install.ps1": "b" * 64,
    }


@pytest.mark.parametrize("text", [
    f"{DIGEST} Bobine.apk",
    f"{DIGEST.upper()}  Bobine.apk",
    f"{DIGEST[:-1]}  Bobine.apk",
    f"{DIGEST}  ../Bobine.apk",
    f"{DIGEST}  dir/Bobine.apk",
    f"{DIGEST}  Bobine.apk ",
    f"{DIGEST}  ",
    "Bobine.apk",
    f"{DIGEST}  Bobine.apk\n\n",
])
def test_malformed_lines_are_refused(text):
    with pytest.raises(ChecksumsError):
        parse_sha256sums(text)


def test_a_file_listed_twice_is_refused():
    with pytest.raises(ChecksumsError):
        parse_sha256sums(f"{DIGEST}  Bobine.apk\n{'b' * 64}  Bobine.apk\n")
