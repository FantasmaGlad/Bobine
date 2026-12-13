"""Packet framing and multiprecision integers of OpenPGP (RFC 4880, sections 3.2 and 4.2)."""
from collections.abc import Iterator

OLD_LENGTH_SIZES = (1, 2, 4)


class PacketError(ValueError):
    """Packet stream truncated or using a framing this reader refuses."""


def take(data: bytes, offset: int, size: int) -> bytes:
    """`size` bytes of `data` from `offset`, refused when the data is shorter."""
    if size < 0 or offset + size > len(data):
        raise PacketError("truncated data")
    return data[offset:offset + size]


def _new_length(data: bytes, offset: int) -> tuple[int, int]:
    first = take(data, offset, 1)[0]
    if first < 192:
        return first, offset + 1
    if first < 224:
        return ((first - 192) << 8) + take(data, offset + 1, 1)[0] + 192, offset + 2
    if first == 255:
        return int.from_bytes(take(data, offset + 1, 4), "big"), offset + 5
    raise PacketError("partial body lengths are refused")


def _old_length(head: int, data: bytes, offset: int) -> tuple[int, int]:
    if head & 3 == 3:
        raise PacketError("indeterminate lengths are refused")
    size = OLD_LENGTH_SIZES[head & 3]
    return int.from_bytes(take(data, offset, size), "big"), offset + size


def packets(data: bytes) -> Iterator[tuple[int, bytes]]:
    """Tag and body of each packet of `data`."""
    offset = 0
    while offset < len(data):
        head = data[offset]
        if not head & 0x80:
            raise PacketError("packet header without its marker bit")
        if head & 0x40:
            tag = head & 0x3F
            length, offset = _new_length(data, offset + 1)
        else:
            tag = (head >> 2) & 0x0F
            length, offset = _old_length(head, data, offset + 1)
        yield tag, take(data, offset, length)
        offset += length


def read_mpi(data: bytes, offset: int) -> tuple[bytes, int]:
    """Magnitude of the multiprecision integer at `offset`, and the offset that follows it."""
    bits = int.from_bytes(take(data, offset, 2), "big")
    size = (bits + 7) // 8
    magnitude = take(data, offset + 2, size)
    if size and magnitude[0].bit_length() != bits - 8 * (size - 1):
        raise PacketError("multiprecision integer with a wrong bit count")
    return magnitude, offset + 2 + size
