"""Lecture d'une réponse distante, interrompue au-delà d'un plafond d'octets."""
from typing import BinaryIO


class ResponseTooLarge(RuntimeError):
    """Réponse distante plus longue que ce que l'appelant accepte."""


def read_bounded(response: BinaryIO, limit: int) -> bytes:
    """Corps de `response`, refusé dès qu'il dépasse `limit` octets."""
    data = response.read(limit + 1)
    if len(data) > limit:
        raise ResponseTooLarge(f"Réponse distante de plus de {limit} octets.")
    return data
