"""ASCII armor of OpenPGP (RFC 4880, section 6)."""
import base64
import binascii

CRC24_INIT = 0xB704CE
CRC24_POLY = 0x1864CFB


class ArmorError(ValueError):
    """Armored block absent, malformed or with a wrong checksum."""


def crc24(data: bytes) -> int:
    crc = CRC24_INIT
    for byte in data:
        crc ^= byte << 16
        for _ in range(8):
            crc <<= 1
            if crc & 0x1000000:
                crc ^= CRC24_POLY
    return crc & 0xFFFFFF


def _block(lines: list[str], label: str) -> list[str]:
    begin, end = f"-----BEGIN {label}-----", f"-----END {label}-----"
    if lines.count(begin) != 1 or lines.count(end) != 1:
        raise ArmorError(f"exactly one {label} block expected")
    body = lines[lines.index(begin) + 1:lines.index(end)]
    if "" not in body:
        raise ArmorError("armor headers are not closed by a blank line")
    return body[body.index("") + 1:]


def _decode(text: str) -> bytes:
    try:
        return base64.b64decode(text, validate=True)
    except binascii.Error as exc:
        raise ArmorError("invalid base64 in the armored block") from exc


def dearmor(text: str, label: str) -> bytes:
    """Binary content of the single armored block `label`, checked against its CRC-24 when present."""
    body = _block([line.strip() for line in text.splitlines()], label)
    checksums = [line[1:] for line in body if line.startswith("=")]
    data = _decode("".join(line for line in body if not line.startswith("=")))
    if len(checksums) > 1:
        raise ArmorError("more than one armor checksum")
    if checksums and int.from_bytes(_decode(checksums[0]), "big") != crc24(data):
        raise ArmorError("armor checksum mismatch")
    return data
