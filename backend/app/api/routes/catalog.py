from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.contract import MEDIA_KINDS, SEARCH_MAX_LENGTH, regex
from app.api.encoded import encoded
from app.api.paging import MAX_OFFSET
from app.catalog.programs import audio_programs, video_programs
from app.catalog.search import catalog, kind_counts
from app.database import get_db
from app.utils._pydantic_compat import list_max_items, pattern_arg
from app.utils.importer.naming import parse_media_name

router = APIRouter(prefix="/api/media", tags=["media"])


class TextRun(BaseModel):
    text: str
    match: bool


class Highlight(BaseModel):
    title: list[TextRun]
    subtitle: list[TextRun]


class MediaEntry(BaseModel):
    kind: str
    id: int
    title: str
    subtitle: str | None = None
    duration_seconds: float | None = None
    available: bool
    highlight: Highlight | None = None


class MediaPage(BaseModel):
    items: list[MediaEntry]
    total: int
    kinds: dict[str, int]
    limit: int
    offset: int


@router.get("", response_model=MediaPage)
async def list_media(
    kind: str | None = Query(None, **pattern_arg(regex(MEDIA_KINDS))),
    q: str | None = Query(None, max_length=SEARCH_MAX_LENGTH),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0, le=MAX_OFFSET),
    db: Session = Depends(get_db),
) -> MediaPage:
    """Médias de toutes les bibliothèques avec leur identifiant de lecture, filtrés et paginés, le nombre par type et le surlignage de la recherche."""
    entries, total = await run_in_threadpool(catalog, db, (kind,) if kind else MEDIA_KINDS, q, limit, offset)
    kinds = await run_in_threadpool(kind_counts, db, q)
    return encoded(MediaPage, {"items": entries, "total": total, "kinds": kinds, "limit": limit, "offset": offset})


NAMED_KINDS = {"video": video_programs, "audio": audio_programs}
MAX_NAME_LENGTH = 512


class NamesRequest(BaseModel):
    kind: str
    names: list[str] = list_max_items(200)


class ProposedName(BaseModel):
    title: str
    program: str
    release: str


@router.post("/names", response_model=list[ProposedName])
def propose_names(body: NamesRequest, db: Session = Depends(get_db)) -> list[ProposedName]:
    """Titre, programme et version proposés pour des noms de fichiers ou de dossiers, avant l'envoi."""
    programs = NAMED_KINDS.get(body.kind)
    if programs is None:
        raise HTTPException(status_code=422, detail=f"Type inconnu : {body.kind[:40]} (video ou audio).")
    if any(len(name) > MAX_NAME_LENGTH for name in body.names):
        raise HTTPException(status_code=422, detail=f"Nom trop long (plus de {MAX_NAME_LENGTH} caractères).")
    known = programs(db)
    return [ProposedName(**vars(parse_media_name(name, known))) for name in body.names]
