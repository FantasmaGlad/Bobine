"""SHA-256 of a release artifact, read from the checksum list its release signs."""
import logging
import urllib.parse
from functools import lru_cache

from app.updates.github import fetch_release_file
from app.updates.signature.armor import ArmorError, dearmor
from app.updates.signature.checksums import ChecksumsError, parse_sha256sums
from app.updates.signature.keys import RsaKey, rsa_keys
from app.updates.signature.packets import PacketError
from app.updates.signature.release_keyring import RELEASE_KEYRING
from app.updates.signature.signature import verify_detached

logger = logging.getLogger(__name__)

CHECKSUMS_NAME = "SHA256SUMS"
SIGNATURE_NAME = "SHA256SUMS.asc"
GITHUB_RELEASE_MAX_ASSETS = 1000
SHA256_HEX_SIZE = 64
NAME_MAX = 255
CHECKSUMS_MAX_BYTES = GITHUB_RELEASE_MAX_ASSETS * (SHA256_HEX_SIZE + 2 + NAME_MAX + 1)
SIGNATURE_PACKET_MAX_BYTES = 5 + 6 + 0xFFFF + 2 + 0xFFFF + 2 + 2 + (0xFFFF + 7) // 8
SIGNATURE_MAX_BYTES = 4 * -(-SIGNATURE_PACKET_MAX_BYTES // 3) * 65 // 64 + 256
REFUSED = "Signature de la version invalide : installation annulée par précaution."


class SignatureRefused(RuntimeError):
    """Release whose checksum list is unsigned, badly signed or silent about the artifact."""


@lru_cache(maxsize=1)
def release_keys() -> tuple[RsaKey, ...]:
    return rsa_keys(dearmor(RELEASE_KEYRING, "PGP PUBLIC KEY BLOCK"))


def _verified_checksums(folder: str) -> dict[str, str]:
    listing = fetch_release_file(f"{folder}/{CHECKSUMS_NAME}", CHECKSUMS_MAX_BYTES)
    armored = fetch_release_file(f"{folder}/{SIGNATURE_NAME}", SIGNATURE_MAX_BYTES)
    try:
        if not verify_detached(listing, armored.decode("ascii"), release_keys()):
            raise SignatureRefused(REFUSED)
        return parse_sha256sums(listing.decode("utf-8"))
    except (ArmorError, PacketError, ChecksumsError, UnicodeDecodeError) as exc:
        logger.warning(f"Signed checksums of {folder} refused: {exc}")
        raise SignatureRefused(REFUSED) from exc


def signed_asset_digest(download_url: str, api_digest: str | None) -> str:
    """`sha256:` digest of the artifact at `download_url`, as signed by its release; also checked against the digest the API announced."""
    folder, _, quoted_name = download_url.rpartition("/")
    name = urllib.parse.unquote(quoted_name)
    expected = _verified_checksums(folder).get(name)
    if expected is None:
        logger.warning(f"{name} is missing from the signed checksums of {folder}")
        raise SignatureRefused(REFUSED)
    if api_digest and api_digest.split(":")[-1].lower() != expected:
        logger.warning(f"Digest announced for {name} differs from the signed checksums")
        raise SignatureRefused(REFUSED)
    return f"sha256:{expected}"
