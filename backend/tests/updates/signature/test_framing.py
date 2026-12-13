import base64

import pytest

from app.updates.signature.armor import ArmorError, crc24, dearmor
from app.updates.signature.packets import PacketError, packets, read_mpi
from app.updates.signature.subpackets import issuer_fingerprint


def _armor(data: bytes, checksum: int | None = None) -> str:
    crc = crc24(data) if checksum is None else checksum
    return "\n".join([
        "-----BEGIN PGP SIGNATURE-----", "", base64.b64encode(data).decode(),
        "=" + base64.b64encode(crc.to_bytes(3, "big")).decode(), "-----END PGP SIGNATURE-----",
    ])


def test_crc24_matches_the_rfc_initial_value_on_empty_input():
    assert crc24(b"") == 0xB704CE


def test_an_armored_block_round_trips_with_its_checksum():
    assert dearmor(_armor(b"\x01\x02\x03"), "PGP SIGNATURE") == b"\x01\x02\x03"


def test_a_wrong_armor_checksum_is_refused():
    with pytest.raises(ArmorError):
        dearmor(_armor(b"\x01\x02\x03", checksum=0), "PGP SIGNATURE")


def test_an_armored_block_of_another_label_is_refused():
    with pytest.raises(ArmorError):
        dearmor(_armor(b"\x01"), "PGP PUBLIC KEY BLOCK")


def test_two_armored_blocks_are_refused():
    with pytest.raises(ArmorError):
        dearmor(_armor(b"\x01") + "\n" + _armor(b"\x02"), "PGP SIGNATURE")


def test_old_and_new_packet_lengths_are_read():
    old_two_bytes = bytes([0x89, 0x00, 0x02]) + b"ab"
    new_one_byte = bytes([0xC2, 0x01]) + b"c"
    new_two_bytes = bytes([0xC2, 0xC0, 0x00]) + b"d" * 192
    new_five_bytes = bytes([0xC2, 0xFF, 0, 0, 0, 1]) + b"e"
    assert list(packets(old_two_bytes + new_one_byte + new_two_bytes + new_five_bytes)) == [
        (2, b"ab"), (2, b"c"), (2, b"d" * 192), (2, b"e"),
    ]


@pytest.mark.parametrize("data", [
    bytes([0x89, 0x00, 0x05]) + b"ab",
    bytes([0xC2, 0xE0]) + b"x",
    bytes([0x8B]) + b"x",
    bytes([0x02, 0x01, 0x00]),
    bytes([0xC2, 0xFF, 0x00]),
])
def test_truncated_or_refused_framing_raises(data):
    with pytest.raises(PacketError):
        list(packets(data))


def test_a_multiprecision_integer_is_read_with_the_offset_that_follows():
    assert read_mpi(bytes([0x00, 0x09, 0x01, 0xFF, 0xAA]), 0) == (b"\x01\xff", 4)


def test_a_multiprecision_integer_with_a_wrong_bit_count_raises():
    with pytest.raises(PacketError):
        read_mpi(bytes([0x00, 0x0A, 0x01, 0xFF]), 0)


def test_a_multiprecision_integer_longer_than_the_data_raises():
    with pytest.raises(PacketError):
        read_mpi(bytes([0x00, 0x20, 0x01]), 0)


def test_the_issuer_fingerprint_is_read_from_the_hashed_area():
    fingerprint = bytes(range(20))
    area = bytes([22, 33, 4]) + fingerprint + bytes([5, 2, 0, 0, 0, 1])
    assert issuer_fingerprint(area) == fingerprint.hex().upper()


def test_an_unknown_critical_subpacket_is_refused():
    with pytest.raises(PacketError):
        issuer_fingerprint(bytes([2, 0x80 | 30, 0]))


def test_an_unknown_subpacket_that_is_not_critical_is_ignored():
    assert issuer_fingerprint(bytes([2, 30, 0])) is None
