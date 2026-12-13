"""RSA keys of an OpenPGP certificate (RFC 4880, sections 5.5.2 and 12.2)."""
import hashlib
from dataclasses import dataclass

from app.updates.signature.packets import packets, read_mpi, take

PUBLIC_KEY_TAG = 6
PUBLIC_SUBKEY_TAG = 14
KEY_VERSION = 4
RSA_ALGORITHMS = frozenset({1, 3})


@dataclass(frozen=True)
class RsaKey:
    fingerprint: str
    modulus: bytes
    exponent: int


def fingerprint(body: bytes) -> str:
    """Version 4 fingerprint of a public key packet body."""
    return hashlib.sha1(b"\x99" + len(body).to_bytes(2, "big") + body).hexdigest().upper()


def _rsa_key(body: bytes) -> RsaKey | None:
    header = take(body, 0, 6)
    if header[0] != KEY_VERSION or header[5] not in RSA_ALGORITHMS:
        return None
    modulus, offset = read_mpi(body, 6)
    exponent, _ = read_mpi(body, offset)
    return RsaKey(fingerprint(body), modulus, int.from_bytes(exponent, "big"))


def rsa_keys(certificate: bytes) -> tuple[RsaKey, ...]:
    """Version 4 RSA primary key and subkeys of a binary certificate."""
    found = (
        _rsa_key(body) for tag, body in packets(certificate)
        if tag in (PUBLIC_KEY_TAG, PUBLIC_SUBKEY_TAG)
    )
    return tuple(key for key in found if key is not None)
