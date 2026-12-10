from __future__ import annotations

from .model import Arg, Call, Spec
from .route import route
from .fields import field_help, provided


SPECS: tuple[Spec, ...] = (
    Spec("library", "set", "change the title, program, release or description of a video",
         lambda c, a: Call("PUT", f"/api/videos/{a.video_id}", provided(a, ("title", "program", "release", "description"))),
         ("PUT /api/videos/{video_id}",),
         (Arg(("video_id",), field_help("video_id"), int),
          *(Arg((f"--{name}",), field_help(name)) for name in ("title", "program", "release", "description"))),
         lambda p, a: f"Video {a.video_id} updated: {p.get('title')}", needs_one_of=("title", "program", "release", "description")),
    Spec("library", "rm", "delete a video and its file (it also leaves the playlists and the schedule)",
         lambda c, a: Call("DELETE", f"/api/videos/{a.video_id}"), ("DELETE /api/videos/{video_id}",),
         (Arg(("video_id",), "video identifier", int),),
         lambda p, a: f"Video {a.video_id} deleted.", confirm="Delete the video {video_id} and its file?"),
    route("library", "programs", "GET", "/api/videos/programs", "known programs"),
    route("library", "rendition", "POST", "/api/videos/{video_id}/web-rendition", "create the light web rendition"),
    route("library", "rendition-rm", "DELETE", "/api/videos/{video_id}/web-rendition", "remove the light web rendition"),
    route("library", "thumbnail", "PUT", "/api/videos/{video_id}/thumbnail", "replace the thumbnail", files=("file",),
          helps={"file": "thumbnail image"}),
    route("library", "normalize", "POST", "/api/videos/{video_id}/normalize", "re-encode for universal playback"),
    route("library", "subtitles", "GET", "/api/videos/{video_id}/subtitles", "list the subtitles"),
    route("library", "subtitle-add", "POST", "/api/videos/{video_id}/subtitles", "add .srt or .vtt subtitles",
          files=("file",), body=("language_code", "language_label"), helps={"file": ".srt or .vtt file"}),
    route("library", "subtitle-rm", "DELETE", "/api/videos/{video_id}/subtitles/{subtitle_id}", "remove subtitles",
          confirm="Remove the subtitles {subtitle_id}?"),
    route("library", "chapters", "GET", "/api/videos/{video_id}/chapters", "list the chapters"),
    route("library", "chapters-set", "PUT", "/api/videos/{video_id}/chapters", "replace the chapters",
          body=("chapters:json",), pos=("chapters",)),
    route("library", "chapters-import", "POST", "/api/videos/{video_id}/chapters/import", "import chapters from a file",
          files=("file",), helps={"file": ".json, .vtt or text file '05:00 Title'"}),
    route("library", "chapters-embedded", "POST", "/api/videos/{video_id}/chapters/from-file", "read the chapters of the video file"),
    route("library", "chapters-export", "GET", "/api/videos/{video_id}/chapters/export", "export the chapters"),
    route("library", "storyboard", "GET", "/api/videos/{video_id}/storyboard", "preview mosaic of the seek bar"),
)
