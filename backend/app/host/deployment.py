"""Detection of the deployment profile and the system behaviour that depends on it: service restart, uninstall, update."""

import platform
from typing import Callable, Literal

from app import release_channel
from app.host.android_runtime import is_android

DeploymentProfile = Literal["linux-desktop", "windows", "macos", "android"]

def get_deployment_profile() -> DeploymentProfile:
    """Detect the deployment profile of the current machine."""
    if is_android():
        return "android"
    system = platform.system()
    if system == "Windows":
        return "windows"
    if system == "Darwin":
        return "macos"
    return "linux-desktop"


class UpdateUnsupported(Exception):
    """Raised by a `ProfileHandler` that cannot apply an automatic update on its profile yet."""

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class ProfileHandler:
    """Common interface: one concrete subclass per profile, in `deployment_profiles/`."""

    profile: DeploymentProfile

    async_completion: bool = False

    release_signature_required: bool = True

    def asset_variant(self) -> str | None:
        """Variant of the release asset to choose when one release publishes several for this profile."""
        return None

    def restart_services(self) -> None:
        """Restart the backend (and the kiosk, if any); used by the reset button and after an update."""
        raise NotImplementedError

    def restart_is_guaranteed(self) -> bool:
        """True when a supervisor (systemd, BobineTray, LaunchAgent) restarts the backend after `restart_services()`."""
        return True

    def can_self_uninstall(self) -> bool:
        """True when `start_uninstall()` can really start the uninstall from the backend itself."""
        return False

    def start_uninstall(self) -> None:
        raise NotImplementedError

    def uninstall_instructions(self) -> str:
        """Message shown instead of the direct action button, for a profile where automatic uninstall is not safe."""
        raise NotImplementedError

    def supports_git_versioning(self) -> bool:
        """True when the installation folder is a git checkout (Linux development machine)."""
        return False

    def is_store_managed(self) -> bool:
        """True when the application comes from a store (Google Play): updates then go through the store, never through the built-in update."""
        return False

    def store_update_status(self) -> dict:
        """State of the update offered by the store (`state`: none, available, downloading, downloaded, installing, failed, unavailable)."""
        return {"state": "unavailable"}

    def store_update_start(self) -> dict:
        """Start the update through the store (store interface, never an APK downloaded by Bobine)."""
        raise UpdateUnsupported("Aucune boutique n'est associée à cette installation.")

    def store_update_complete(self) -> dict:
        """Install an update already downloaded by the store."""
        raise UpdateUnsupported("Aucune boutique n'est associée à cette installation.")

    def store_open_listing(self) -> dict:
        """Open the page of the application in the store."""
        raise UpdateUnsupported("Aucune boutique n'est associée à cette installation.")

    def tries_port80_redirect(self) -> bool:
        """True when Bobine can try to listen on port 80 itself to redirect."""
        return True

    def can_auto_apply(self) -> bool:
        """True when this profile allows the automatic application of an update."""
        return self.supports_git_versioning()

    def can_schedule_auto_apply(self) -> bool:
        """True when the daily schedule can trigger this profile without human supervision."""
        return False

    def apply_update(
        self,
        target_tag: str | None = None,
        download_url: str | None = None,
        asset_digest: str | None = None,
        report: "Callable[..., None] | None" = None,
    ) -> None:
        """Apply the update (typically `git checkout <tag>` or installer download and restart)."""
        raise UpdateUnsupported(
            "La mise à jour automatique n'est pas encore disponible sur ce "
            "profil — téléchargez la dernière version depuis les releases "
            "GitHub du projet (github.com/FantasmaGlad/Bobine/releases)."
        )


_handler: ProfileHandler | None = None


def get_profile_handler() -> ProfileHandler:
    """Handler for the profile of the current machine, cached (the profile never changes at runtime)."""
    global _handler
    if _handler is None:
        profile = get_deployment_profile()
        if profile == "windows":
            from app.host.deployment_profiles.windows import WindowsHandler
            _handler = WindowsHandler()
        elif profile == "macos":
            from app.host.deployment_profiles.macos import MacOSHandler
            _handler = MacOSHandler()
        elif profile == "android":
            from app.host.deployment_profiles.android import AndroidHandler
            _handler = AndroidHandler()
        else:
            from app.host.deployment_profiles.linux_desktop import LinuxDesktopHandler
            _handler = LinuxDesktopHandler()
    return _handler


def resolve_update_channel(stored: object) -> release_channel.ChannelChoice:
    """Effective channel of this installation."""
    locked = release_channel.DEFAULT_CHANNEL if get_profile_handler().is_store_managed() else None
    return release_channel.resolve(stored, locked=locked)
