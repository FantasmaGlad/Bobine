from __future__ import annotations

from pathlib import Path
from typing import List

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.responses import Message, binary
from app.database import get_db
from app.media.subtitles import MAX_SUBTITLE_BYTES
from app.videos.subtitles import SubtitleRejected, delete_subtitle as remove_subtitle, save_uploaded_subtitle
from app.videos.events import notify_library
from app.api.schema import RowId

from .lookup import subtitle_or_404, video_or_404
from .schemas import VideoSubtitleResponse, subtitle_response

router = APIRouter()


@router.get("/{video_id}/subtitles", response_model=List[VideoSubtitleResponse])
def list_subtitles(video_id: RowId, db: Session = Depends(get_db)):
    """List the subtitle tracks of a video."""
    return [subtitle_response(sub) for sub in video_or_404(db, video_id).subtitles]


@router.post("/{video_id}/subtitles", response_model=VideoSubtitleResponse)
def upload_subtitle(
    video_id: RowId,
    file: UploadFile = File(...),
    language_code: str | None = Form(None),
    language_label: str | None = Form(None),
    db: Session = Depends(get_db),
):
    """Import a .srt or .vtt file for a video, convert it to WebVTT when needed and record it."""
    video_or_404(db, video_id)
    content = file.file.read(MAX_SUBTITLE_BYTES + 1)
    try:
        sub = save_uploaded_subtitle(db, video_id, file.filename or "subtitles.srt", content, language_code, language_label)
    except SubtitleRejected as exc:
        raise HTTPException(status_code=exc.status, detail=exc.detail)
    notify_library("subtitles_changed")
    return subtitle_response(sub)


@router.delete("/{video_id}/subtitles/{subtitle_id}", response_model=Message)
def delete_subtitle(video_id: RowId, subtitle_id: RowId, db: Session = Depends(get_db)):
    """Delete a subtitle track on disk and in the database."""
    remove_subtitle(db, subtitle_or_404(db, video_id, subtitle_id))
    notify_library("subtitles_changed")
    return {"message": "Sous-titre supprimé"}


@router.get("/{video_id}/subtitles/{subtitle_id}/vtt", **binary("text/vtt"))
def get_subtitle_vtt(video_id: RowId, subtitle_id: RowId, db: Session = Depends(get_db)):
    """Serve the WebVTT file for HTML5 <track> elements with the right CORS and Content-Type headers."""
    path = Path(subtitle_or_404(db, video_id, subtitle_id).file_path)
    db.close()
    if not path.exists():
        raise HTTPException(status_code=404, detail="Fichier de sous-titres manquant sur disque")
    return FileResponse(
        str(path),
        media_type="text/vtt; charset=utf-8",
        headers={"Access-Control-Allow-Origin": "*", "Cache-Control": "public, max-age=3600"},
    )
