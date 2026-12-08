#!/usr/bin/env python3
"""Usage : release-gitlab.py <tag VX.Y.Z> <dossier des fichiers de la release GitHub>"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

PROJECT = "FantasmaGlad/Bobine"
API = "https://gitlab.com/api/v4/projects/" + urllib.parse.quote(PROJECT, safe="")
TAG_POLLS = 20
TAG_POLL_SECONDS = 30


def call(method: str, url: str, data: bytes | None = None, content_type: str = "application/json"):
    request = urllib.request.Request(url, data=data, method=method, headers={
        "PRIVATE-TOKEN": os.environ["GITLAB_TOKEN"], "Content-Type": content_type})
    with urllib.request.urlopen(request, timeout=600) as response:
        return json.loads(response.read() or b"null")


def exists(url: str) -> bool:
    try:
        call("GET", url)
        return True
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return False
        raise


def wait_for_tag(tag: str) -> None:
    for _ in range(TAG_POLLS):
        if exists(f"{API}/repository/tags/{urllib.parse.quote(tag, safe='')}"):
            return
        time.sleep(TAG_POLL_SECONDS)
    sys.exit(f"ERREUR : le tag {tag} n'est pas sur GitLab")


def package_url(tag: str, name: str) -> str:
    version = tag.removeprefix("V")
    return f"{API}/packages/generic/bobine/{version}/{urllib.parse.quote(name, safe='')}"


def notes(tag: str, body: str) -> str:
    return f"""{body.strip()}

---

Mirror of https://github.com/{PROJECT}/releases/tag/{tag}, same files.

`SHA256SUMS` is signed by the Bobine package signing key, https://packages.bobine.fit/bobine.gpg (fingerprint in `docs/SECURITY.md`).

```
gpg --import bobine.gpg
gpg --verify SHA256SUMS.asc SHA256SUMS
sha256sum --check --ignore-missing SHA256SUMS
```
"""


def main() -> None:
    tag, directory = sys.argv[1], Path(sys.argv[2])
    release_url = f"{API}/releases/{urllib.parse.quote(tag, safe='')}"
    if exists(release_url):
        call("PUT", release_url, json.dumps({
            "name": os.environ["TITLE"], "description": notes(tag, os.environ["NOTES"])}).encode())
        print(f"la release {tag} est déjà sur GitLab : titre et notes mis à jour")
        return
    wait_for_tag(tag)
    links = []
    for path in sorted(directory.iterdir()):
        url = package_url(tag, path.name)
        call("PUT", url, path.read_bytes(), "application/octet-stream")
        links.append({"name": path.name, "url": url, "link_type": "package"})
        print("envoyé", path.name)
    release = call("POST", f"{API}/releases", json.dumps({
        "tag_name": tag, "name": os.environ["TITLE"], "description": notes(tag, os.environ["NOTES"]),
        "assets": {"links": links}}).encode())
    print("release", release["tag_name"], len(release["assets"]["links"]), "fichiers")


if __name__ == "__main__":
    main()
