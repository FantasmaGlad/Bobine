"""Version 4 detached signature over a binary document (RFC 4880, sections 5.2.3 and 5.2.4)."""
import hashlib
from collections.abc import Iterable
from dataclasses import dataclass

from app.updates.signature.armor import dearmor
from app.updates.signature.keys import RSA_ALGORITHMS, RsaKey
from app.updates.signature.packets import PacketError, packets, read_mpi, take
from app.updates.signature.rsa import pkcs1_v15_valid
from app.updates.signature.subpackets import issuer_fingerprint

SIGNATURE_TAG = 2
SIGNATURE_VERSION = 4
BINARY_DOCUMENT = 0x00
HASH_ALGORITHMS = {8: "sha256", 10: "sha512"}
ARMOR_LABEL = "PGP SIGNATURE"


@dataclass(frozen=True)
class Signature:
    hash_name: str
    hashed: bytes
    digest_prefix: bytes
    value: bytes
    issuer: str | None


def _single_signature(data: bytes) -> bytes:
    found = list(packets(data))
    if len(found) != 1 or found[0][0] != SIGNATURE_TAG:
        raise PacketError("exactly one signature packet expected")
    return found[0][1]


def parse_signature(data: bytes) -> Signature:
    """Detached signature of a binary document, made by an RSA key with SHA-256 or SHA-512."""
    body = _single_signature(data)
    version, kind, algorithm, hash_id = take(body, 0, 4)
    if version != SIGNATURE_VERSION or kind != BINARY_DOCUMENT or algorithm not in RSA_ALGORITHMS:
        raise PacketError("not a version 4 RSA signature of a binary document")
    if hash_id not in HASH_ALGORITHMS:
        raise PacketError(f"hash algorithm {hash_id} is refused")
    hashed_end = 6 + int.from_bytes(take(body, 4, 2), "big")
    unhashed_end = hashed_end + 2 + int.from_bytes(take(body, hashed_end, 2), "big")
    value, end = read_mpi(body, unhashed_end + 2)
    if end != len(body):
        raise PacketError("trailing bytes after the signature value")
    return Signature(
        hash_name=HASH_ALGORITHMS[hash_id],
        hashed=take(body, 0, hashed_end),
        digest_prefix=take(body, unhashed_end, 2),
        value=value,
        issuer=issuer_fingerprint(body[6:hashed_end]),
    )


def signed_digest(signature: Signature, document: bytes) -> bytes:
    """Digest the signer computed over `document` and the hashed part of the signature."""
    hasher = hashlib.new(signature.hash_name, document)
    hasher.update(signature.hashed)
    hasher.update(b"\x04\xff" + len(signature.hashed).to_bytes(4, "big"))
    return hasher.digest()


def verify_detached(document: bytes, armored_signature: str, keys: Iterable[RsaKey]) -> bool:
    """True when `armored_signature` is a valid signature of `document` by one of `keys`."""
    signature = parse_signature(dearmor(armored_signature, ARMOR_LABEL))
    digest = signed_digest(signature, document)
    if digest[:2] != signature.digest_prefix:
        return False
    return any(
        pkcs1_v15_valid(signature.value, key.modulus, key.exponent, signature.hash_name, digest)
        for key in keys
        if signature.issuer in (None, key.fingerprint)
    )
