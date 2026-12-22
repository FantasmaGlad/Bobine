#!/usr/bin/env python3
"""Usage: release-gitea.py <tag VX.Y.Z> <folder of the GitHub release files>"""
import hashlib
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

PROJECT = "FantasmaGlad/Bobine"
API = f"https://gitea.com/api/v1/repos/{PROJECT}"
STABLE = re.compile(r"V(\d+)\.(\d+)\.(\d+)")


def call(method: str, url: str, data: bytes | None = None, content_type: str = "application/json"):
    request = urllib.request.Request(url, data=data, method=method, headers={
        "Authorization": f"token {os.environ['GITEA_TOKEN']}", "Content-Type": content_type})
    with urllib.request.urlopen(request, timeout=600) as response:
        return json.loads(response.read() or b"null")


def releases() -> list[dict]:
    return call("GET", f"{API}/releases?limit=50")


def notes(tag: str, body: str) -> str:
    return f"""{body.strip()}

Mirror of https://github.com/{PROJECT}/releases/tag/{tag}, same files.

`SHA256SUMS` is signed by the Bobine package signing key, https://packages.bobine.fit/bobine.gpg (fingerprint in `docs/SECURITY.md`).

```
gpg --import bobine.gpg
gpg --verify SHA256SUMS.asc SHA256SUMS
sha256sum --check --ignore-missing SHA256SUMS
```
"""


def upload(release: int, path: Path) -> None:
    data = path.read_bytes()
    asset = call("POST", f"{API}/releases/{release}/assets?name={urllib.parse.quote(path.name, safe='')}",
                 data, "application/octet-stream")
    if (asset["size"], asset["digest"]) != (len(data), f"sha256:{hashlib.sha256(data).hexdigest()}"):
        sys.exit(f"ERROR: {path.name} differs on Gitea")
    print("uploaded", path.name)


def publish(tag: str, directory: Path) -> None:
    call("GET", f"{API}/tags/{urllib.parse.quote(tag, safe='')}")
    release = call("POST", f"{API}/releases", json.dumps({
        "tag_name": tag, "name": os.environ["TITLE"], "body": notes(tag, os.environ["NOTES"]), "draft": True}).encode())
    files = sorted(directory.iterdir())
    for path in files:
        upload(release["id"], path)
    call("PATCH", f"{API}/releases/{release['id']}", json.dumps({"draft": False}).encode())
    print("release", tag, len(files), "files")


def older_than(current: str, tags: list[str]) -> list[str]:
    limit = tuple(int(part) for part in STABLE.fullmatch(current).groups())
    return [tag for tag in tags
            if (match := STABLE.fullmatch(tag)) and tuple(int(part) for part in match.groups()) < limit]


def main() -> None:
    tag, directory = sys.argv[1], Path(sys.argv[2])
    known = releases()
    copies = [release for release in known if release["tag_name"] == tag]
    for release in copies:
        if release["draft"]:
            call("DELETE", f"{API}/releases/{release['id']}")
            print(f"incomplete copy of {tag} removed from Gitea")
    published = [release for release in copies if not release["draft"]]
    if published:
        call("PATCH", f"{API}/releases/{published[0]['id']}", json.dumps({
            "name": os.environ["TITLE"], "body": notes(tag, os.environ["NOTES"])}).encode())
        print(f"the release {tag} is already on Gitea: title and notes updated")
    else:
        publish(tag, directory)
    old = older_than(tag, [release["tag_name"] for release in known])
    for release in known:
        if release["tag_name"] in old:
            call("DELETE", f"{API}/releases/{release['id']}")
            print(f"release {release['tag_name']} removed from Gitea, tag kept")


if __name__ == "__main__":
    main()
