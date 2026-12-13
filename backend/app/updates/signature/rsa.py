"""RSASSA-PKCS1-v1_5 signature verification (RFC 8017, section 8.2.2)."""
import hmac

DIGEST_INFO = {
    "sha256": bytes.fromhex("3031300d060960864801650304020105000420"),
    "sha512": bytes.fromhex("3051300d060960864801650304020305000440"),
}
MIN_PADDING = 8


def pkcs1_v15_valid(signature: bytes, modulus: bytes, exponent: int, hash_name: str, digest: bytes) -> bool:
    """True when `signature` is the PKCS#1 v1.5 signature of `digest` under the key (`modulus`, `exponent`)."""
    size = len(modulus)
    suffix = b"\x00" + DIGEST_INFO[hash_name] + digest
    padding = size - 2 - len(suffix)
    n = int.from_bytes(modulus, "big")
    s = int.from_bytes(signature, "big")
    if len(signature) > size or padding < MIN_PADDING or s >= n:
        return False
    expected = b"\x00\x01" + b"\xff" * padding + suffix
    return hmac.compare_digest(pow(s, exponent, n).to_bytes(size, "big"), expected)
