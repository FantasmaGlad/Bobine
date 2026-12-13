import base64
import random
import shutil
import subprocess
from pathlib import Path

import pytest

from app.updates.signature.armor import ArmorError, crc24, dearmor
from app.updates.signature.keys import rsa_keys
from app.updates.signature.packets import PacketError, packets
from app.updates.signature.release import release_keys
from app.updates.signature.signature import parse_signature, verify_detached

FIXTURES = Path(__file__).parent / "fixtures"
CHECKSUMS = (FIXTURES / "SHA256SUMS").read_bytes()
SIGNATURE = (FIXTURES / "SHA256SUMS.asc").read_text(encoding="ascii")
SIGNING_SUBKEY = "941B6F526A7259F4694CF4BC1B5D18A976FAAD15"


def test_the_published_checksums_of_7_0_0_verify_against_the_bundled_keys():
    assert verify_detached(CHECKSUMS, SIGNATURE, release_keys())


def test_the_signature_names_the_signing_subkey_and_sha512():
    signature = parse_signature(dearmor(SIGNATURE, "PGP SIGNATURE"))
    assert (signature.issuer, signature.hash_name) == (SIGNING_SUBKEY, "sha512")


def test_one_changed_byte_of_the_checksums_is_refused():
    assert not verify_detached(CHECKSUMS.replace(b"95216c1f", b"95216c1e"), SIGNATURE, release_keys())


def test_appended_checksums_are_refused():
    assert not verify_detached(CHECKSUMS + b"0" * 64 + b"  extra.exe\n", SIGNATURE, release_keys())


def test_a_signature_without_a_known_key_is_refused():
    assert not verify_detached(CHECKSUMS, SIGNATURE, ())


def test_a_key_with_another_fingerprint_is_not_tried():
    impostors = [key for key in release_keys() if key.fingerprint != SIGNING_SUBKEY]
    assert not verify_detached(CHECKSUMS, SIGNATURE, impostors)


def _armor(data: bytes) -> str:
    checksum = base64.b64encode(crc24(data).to_bytes(3, "big")).decode()
    return f"-----BEGIN PGP SIGNATURE-----\n\n{base64.b64encode(data).decode()}\n={checksum}\n-----END PGP SIGNATURE-----\n"


def _signed_positions(raw: bytes) -> list[int]:
    header = len(raw) - len(next(body for _, body in packets(raw)))
    hashed_end = header + len(parse_signature(raw).hashed)
    unhashed_end = hashed_end + 2 + int.from_bytes(raw[hashed_end:hashed_end + 2], "big")
    return [i for i in range(len(raw)) if not hashed_end + 2 <= i < unhashed_end]


def test_seeded_bit_flips_outside_the_unhashed_area_never_verify():
    rng = random.Random(20261213)
    raw = dearmor(SIGNATURE, "PGP SIGNATURE")
    positions = _signed_positions(raw)
    assert verify_detached(CHECKSUMS, _armor(raw), release_keys())
    for _ in range(400):
        mutated = bytearray(raw)
        for _ in range(rng.randint(1, 4)):
            mutated[rng.choice(positions)] ^= 1 << rng.randrange(8)
        try:
            assert not verify_detached(CHECKSUMS, _armor(bytes(mutated)), release_keys())
        except PacketError:
            pass


def test_seeded_deletions_in_the_base64_body_raise_or_refuse():
    rng = random.Random(7)
    body_start = SIGNATURE.index("\n\n") + 2
    body_end = SIGNATURE.index("\n=")
    positions = [i for i in range(body_start, body_end) if SIGNATURE[i] != "\n"]
    for _ in range(300):
        cut = rng.choice(positions)
        text = SIGNATURE[:cut] + SIGNATURE[cut + 1:]
        try:
            assert not verify_detached(CHECKSUMS, text, release_keys())
        except (ArmorError, PacketError):
            pass


@pytest.fixture(scope="module")
def gnupg(tmp_path_factory):
    if shutil.which("gpg") is None:
        pytest.skip("gpg absent: signatures made by another key cannot be produced")
    home = tmp_path_factory.mktemp("gnupg")
    home.chmod(0o700)

    def gpg(*args: str, data: bytes | None = None) -> bytes:
        command = ["gpg", "--homedir", str(home), "--batch", "--yes", "--passphrase", "", "--pinentry-mode", "loopback", *args]
        return subprocess.run(command, input=data, check=True, capture_output=True).stdout

    gpg("--quick-gen-key", "Test <test@example.invalid>", "rsa2048", "sign", "never")
    return gpg


@pytest.mark.parametrize("digest", ["SHA256", "SHA512"])
def test_a_signature_by_another_key_verifies_only_against_that_key(gnupg, digest):
    signature = gnupg("--armor", "--detach-sign", "--digest-algo", digest, data=CHECKSUMS).decode("ascii")
    foreign = rsa_keys(dearmor(gnupg("--armor", "--export").decode("ascii"), "PGP PUBLIC KEY BLOCK"))
    assert verify_detached(CHECKSUMS, signature, foreign)
    assert not verify_detached(CHECKSUMS, signature, release_keys())


def test_a_text_mode_signature_is_refused(gnupg):
    signature = gnupg("--armor", "--detach-sign", "--textmode", data=CHECKSUMS).decode("ascii")
    with pytest.raises(PacketError):
        verify_detached(CHECKSUMS, signature, ())
