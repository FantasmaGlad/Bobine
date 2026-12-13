import base64
import re
import subprocess
import sys
from pathlib import Path

from app.updates.signature.armor import dearmor
from app.updates.signature.keys import PUBLIC_KEY_TAG, fingerprint, rsa_keys
from app.updates.signature.packets import packets

ROOT = Path(__file__).resolve().parents[3]
PRIMARY = "B77D96D72F84F36ACAA3F8729CBF497D829EE15A"
KEYRING = ROOT / "packaging" / "linux" / "keyring"
GENERATOR = ROOT / "scripts" / "generators" / "export_release_keyring.py"


def _certificate() -> bytes:
    return dearmor((KEYRING / "bobine.asc").read_text(encoding="ascii"), "PGP PUBLIC KEY BLOCK")


def test_bundled_key_is_the_pinned_primary():
    primaries = [body for tag, body in packets(_certificate()) if tag == PUBLIC_KEY_TAG]
    assert [fingerprint(body) for body in primaries] == [PRIMARY]


def test_install_ps1_accepts_exactly_the_bundled_subkeys():
    subkeys = {base64.b64encode(key.modulus).decode() for key in rsa_keys(_certificate()) if key.fingerprint != PRIMARY}
    script = (ROOT / "packaging" / "windows" / "install.ps1").read_text(encoding="utf-8")
    block = re.search(r"\$SigningKeyModuli = @\((.*?)\)", script, re.S).group(1)
    assert set(re.findall(r"'([A-Za-z0-9+/=]+)'", block)) == subkeys


def test_refresh_script_and_packages_use_the_same_primary():
    refresh = (KEYRING / "refresh-release-keyring").read_text(encoding="utf-8")
    assert f"PRIMARY={PRIMARY}" in refresh
    for hook in ("packaging/linux/DEBIAN/postinst", "packaging/rpm/bobine.spec", "packaging/arch/bobine.install"):
        assert "/usr/lib/bobine/refresh-release-keyring" in (ROOT / hook).read_text(encoding="utf-8"), hook


def test_backend_copy_of_the_keyring_is_up_to_date():
    result = subprocess.run([sys.executable, str(GENERATOR), "--check"], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
