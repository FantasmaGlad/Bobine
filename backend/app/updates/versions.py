"""Pure comparison between the installed build and a release."""
import re
from typing import Any
from app.release_channel import ROLLING_CHANNEL_IDS


STABLE_TAG_RE = re.compile(r"^V\d+\.\d+\.\d+$")


SHA_RE = re.compile(r"^[0-9a-f]{7,40}$")


def parse_version(version_str: str) -> tuple[tuple[int, int, int], tuple]:
    """Parse a string `V3.0.1` or `V3.0.1-beta.2` into a sort key that follows semver precedence."""
    s = (version_str or "").strip()
    if s[:1] in ("v", "V"):
        s = s[1:]
    base_part, _, prerelease_part = s.partition("-")
    base_numbers = [int(n) for n in re.findall(r"\d+", base_part)[:3]]
    base_numbers += [0] * (3 - len(base_numbers))
    base = (base_numbers[0], base_numbers[1], base_numbers[2])

    if not prerelease_part:
        return base, (1,)

    parsed_ids: tuple = tuple(
        (0, int(part)) if part.isdigit() else (1, part)
        for part in prerelease_part.split(".")
        if part
    )
    return base, (0, *parsed_ids)


def short_sha(sha: str | None, length: int = 7) -> str:
    return (sha or "")[:length]


def commit_based_update(local_commit: str, release_data: dict[str, Any]) -> bool:
    """A rolling channel (curated Beta or Canary) has no version number that advances at each build (fixed tag): the comparison is made on the commit instead of a semantic version."""
    remote_commit = short_sha(release_data.get("target_commitish"))
    if not remote_commit or local_commit in ("unknown", ""):
        return False
    return not remote_commit.startswith(local_commit) and not local_commit.startswith(remote_commit)


def rolling_tag_update(local_commit: str, release_data: dict[str, Any], tag_name: str) -> dict[str, Any]:
    """Decision for a rolling channel (curated Beta or Canary), parameterized by the name of the moving tag; see `commit_based_update`."""
    remote_short = short_sha(release_data.get("target_commitish"))
    return {
        "has_update": commit_based_update(local_commit, release_data),
        "is_downgrade": False,
        "latest_version": f"{tag_name} ({remote_short})" if remote_short else tag_name,
    }


def evaluate_update(channel: str, local: dict[str, Any], release_data: dict[str, Any]) -> dict[str, Any]:
    """Pure decision (no I/O, testable): is there something to install for this channel, and is it a step back?"""
    if channel in ROLLING_CHANNEL_IDS:
        return rolling_tag_update(local["current_commit"], release_data, channel)
    latest_tag = release_data.get("tag_name") or ""
    latest, current = parse_version(latest_tag), parse_version(local["current_version"])
    if latest > current:
        return {"has_update": True, "is_downgrade": False, "latest_version": latest_tag}
    if local.get("local_rolling_channel") and latest != current:
        return {"has_update": True, "is_downgrade": True, "latest_version": latest_tag}
    return {"has_update": False, "is_downgrade": False, "latest_version": latest_tag}


def release_target_ref(release_data: dict[str, Any]) -> str | None:
    """Git reference to compare with the local build: the SHA of the release when it is known (moving tag of a rolling channel), otherwise its tag (Stable)."""
    commitish = (release_data.get("target_commitish") or "").lower()
    if SHA_RE.fullmatch(commitish):
        return commitish
    tag = release_data.get("tag_name") or ""
    return tag or None
