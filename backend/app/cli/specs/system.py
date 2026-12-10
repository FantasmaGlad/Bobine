from __future__ import annotations

from app.api.contract import CHANNELS, DASHBOARD_CHANNELS

from .model import Spec
from .route import route

_CHANNEL = "channel=" + "|".join(CHANNELS)

SPECS: tuple[Spec, ...] = (
    route("settings", "media-native", "GET", "/api/settings/media-native", "state of the native media component"),
    route("settings", "logo", "POST", "/api/settings/logo", "import a custom logo", files=("file",),
          helps={"file": "logo image"}),
    route("settings", "logo-rm", "DELETE", "/api/settings/logo", "remove the custom logo", confirm="Remove the custom logo?"),
    route("settings", "lid", "GET", "/api/settings/laptop-lid", "behaviour when the lid closes"),
    route("settings", "lid-set", "POST", "/api/settings/laptop-lid", "stay on with the lid closed (on/off)",
          body=("prevent_sleep:bool",), pos=("prevent_sleep",)),
    route("settings", "screen-sleep", "GET", "/api/settings/screen-sleep", "system delay that turns the screen off"),
    route("settings", "storage", "GET", "/api/settings/storage", "storage usage"),
    route("interrupted", "get", "GET", "/api/playback/interrupted", "playback interrupted by a restart", query=(_CHANNEL,)),
    route("interrupted", "resume", "POST", "/api/playback/interrupted/resume", "resume the interrupted playback", query=(_CHANNEL,)),
    route("interrupted", "dismiss", "DELETE", "/api/playback/interrupted", "forget the interrupted playback", query=(_CHANNEL,)),
    route("metrics", "ratings", "GET", "/api/metrics/ratings", "ratings given to the courses",
          query=("video_id:int", "channel=" + "|".join(DASHBOARD_CHANNELS), "limit:int"), helps={"limit": "maximum number of ratings"}),
)
