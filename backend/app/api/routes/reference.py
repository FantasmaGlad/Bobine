"""Référence de l'API et de la commande bobine servie par l'instance elle-même."""

from fastapi import APIRouter, Request

from app.api.responses import Reference
from app.reference.instance import instance_reference

router = APIRouter()


@router.get("/api/reference", response_model=Reference)
def get_reference(request: Request):
    """Routes de l'API et commandes bobine de la version installée."""
    return instance_reference(request.app)
