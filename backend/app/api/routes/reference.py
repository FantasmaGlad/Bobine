"""Reference of the API and of the bobine command served by the instance itself."""

from fastapi import APIRouter, Request

from app.api.responses import Reference
from app.reference.instance import instance_reference

router = APIRouter()


@router.get("/api/reference", response_model=Reference)
def get_reference(request: Request):
    """API routes and bobine commands of the installed version."""
    return instance_reference(request.app)
