from __future__ import annotations

from app.api.contract import MOUNT_MODES, STORAGE_IMPORT_KINDS

from .model import Spec
from .route import route

_VOLUME = "/api/storage/volumes/{key}"
_KIND = "kind=" + "|".join(STORAGE_IMPORT_KINDS)
_OPTIONS = ("read_only:bool", "noatime:bool", "noexec:bool", "standby_minutes:int", "smart_monitor:bool", "auto_mount_library:bool")

SPECS: tuple[Spec, ...] = (
    route("storage", "mount", "POST", f"{_VOLUME}/mount", "mount a drive", body=("mode=" + "|".join(MOUNT_MODES),)),
    route("storage", "unmount", "POST", f"{_VOLUME}/unmount", "unmount a drive"),
    route("storage", "eject", "POST", f"{_VOLUME}/eject", "eject a drive"),
    route("storage", "health", "GET", f"{_VOLUME}/health", "health of a drive", query=("refresh:bool",)),
    route("storage", "trim", "POST", f"{_VOLUME}/trim", "free the unused blocks (TRIM)"),
    route("storage", "volume-set", "PUT", f"{_VOLUME}/settings", "options of a drive", body=_OPTIONS, require_one=True),
    route("storage", "defaults-set", "PUT", "/api/storage/settings", "default options of the drives", body=_OPTIONS, require_one=True),
    route("storage", "import", "POST", f"{_VOLUME}/import", "copy files from the drive into the library",
          body=(_KIND, "entries:json", "force:bool"), pos=("kind", "entries")),
    route("storage", "index", "POST", f"{_VOLUME}/index", "index files without copying them",
          body=(_KIND, "entries:json", "force:bool"), pos=("kind", "entries")),
    route("storage", "export", "POST", f"{_VOLUME}/export", "copy media to the drive",
          body=("kind", "ids:ints", "dest"), pos=("kind", "ids"), helps={"kind": "media type: video, audio or radio"}),
    route("storage", "library", "POST", f"{_VOLUME}/library", "declare the drive as a library", body=("nickname",)),
    route("storage", "library-rm", "DELETE", f"{_VOLUME}/library", "remove the library (files kept)",
          query=("purge:bool",), confirm="Remove the library from the drive {key}?"),
    route("storage", "advisor", "GET", "/api/storage/advisor/format", "recommended file system",
          query=("host", "others", "media", "legacy:bool")),
    route("storage", "portable-mount", "POST", "/api/storage/portable/{device_id}/mount", "mount a portable device"),
    route("storage", "portable-unmount", "POST", "/api/storage/portable/{device_id}/unmount", "unmount a portable device"),
    route("storage", "format-plan", "POST", "/api/storage/format/plan", "prepare the formatting of a drive (token)",
          body=("key", "travels:strs"), pos=("key",)),
    route("storage", "format", "POST", "/api/storage/format/execute", "format a drive (erases everything)",
          body=("key", "token", "fs", "label", "confirm", "acknowledged:bool"), pos=("key", "fs", "label"),
          confirm="Format the drive {key}? All its data will be erased."),
    route("storage", "format-active", "GET", "/api/storage/format/active", "formatting in progress"),
    route("storage", "format-job", "GET", "/api/storage/format/jobs/{job_id}", "state of a formatting job"),
    route("storage", "format-cancel", "DELETE", "/api/storage/format/jobs/{job_id}", "cancel a formatting job"),
)
