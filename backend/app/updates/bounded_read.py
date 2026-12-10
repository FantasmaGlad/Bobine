"""Read of a remote response, interrupted beyond a byte limit."""
from typing import BinaryIO


class ResponseTooLarge(RuntimeError):
    """Remote response longer than what the caller accepts."""


def read_bounded(response: BinaryIO, limit: int) -> bytes:
    """Body of `response`, refused as soon as it exceeds `limit` bytes."""
    data = response.read(limit + 1)
    if len(data) > limit:
        raise ResponseTooLarge(f"Réponse distante de plus de {limit} octets.")
    return data
