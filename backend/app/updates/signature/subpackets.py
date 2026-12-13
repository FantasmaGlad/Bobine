"""Signature subpackets of OpenPGP (RFC 4880, section 5.2.3.1)."""
from collections.abc import Iterator

from app.updates.signature.packets import PacketError, take

CREATION_TIME = 2
ISSUER_KEY_ID = 16
ISSUER_FINGERPRINT = 33
UNDERSTOOD = frozenset({CREATION_TIME, ISSUER_KEY_ID, ISSUER_FINGERPRINT})
CRITICAL = 0x80
FINGERPRINT_V4 = 4
FINGERPRINT_V4_SIZE = 20


def _length(area: bytes, offset: int) -> tuple[int, int]:
    first = take(area, offset, 1)[0]
    if first < 192:
        return first, offset + 1
    if first < 255:
        return ((first - 192) << 8) + take(area, offset + 1, 1)[0] + 192, offset + 2
    return int.from_bytes(take(area, offset + 1, 4), "big"), offset + 5


def subpackets(area: bytes) -> Iterator[tuple[int, bool, bytes]]:
    """Type, critical flag and content of each subpacket of `area`."""
    offset = 0
    while offset < len(area):
        length, offset = _length(area, offset)
        if length < 1:
            raise PacketError("empty signature subpacket")
        body = take(area, offset, length)
        yield body[0] & ~CRITICAL, bool(body[0] & CRITICAL), body[1:]
        offset += length


def issuer_fingerprint(area: bytes) -> str | None:
    """Issuer fingerprint of a hashed area; refuses a critical subpacket this reader does not understand."""
    issuer = None
    for kind, critical, content in subpackets(area):
        if critical and kind not in UNDERSTOOD:
            raise PacketError(f"critical signature subpacket {kind} is not understood")
        if kind == ISSUER_FINGERPRINT and content[:1] == bytes([FINGERPRINT_V4]):
            if len(content) != 1 + FINGERPRINT_V4_SIZE:
                raise PacketError("malformed issuer fingerprint")
            issuer = content[1:].hex().upper()
    return issuer
