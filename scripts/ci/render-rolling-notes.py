#!/usr/bin/env python3
"""Render the rolling release notes (canary, beta): download and installation sections, or the table of changes read from `git log --format=%h%x09%s` on standard input.

Usage: render-rolling-notes.py <canary|beta|changes>
"""
from __future__ import annotations

import html
import importlib.util
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("release_channel_notes", ROOT / "backend/app/release_channel.py")
registry = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = registry
SPEC.loader.exec_module(registry)

REPOSITORY = "FantasmaGlad/Bobine"
PACKAGES = "https://packages.bobine.fit"
SIGNING_FINGERPRINT = "B77D96D72F84F36ACAA3F8729CBF497D829EE15A"
LABELS = {"canary": "Canary", "beta": "Beta"}


def glibc_floor() -> str:
    return (ROOT / "packaging/common/MIN_GLIBC").read_text(encoding="utf-8").strip()


ASSETS = f"https://raw.githubusercontent.com/{REPOSITORY}/main/Assets"


def logo(path: str, alt: str) -> str:
    return f'<img src="{ASSETS}/{path}" width="20" height="20" valign="middle" alt="{alt}">'


TERMINAL = """\
## Install from a terminal

Each command installs @L@.

@WINDOWS@ **Windows**: `& ([scriptblock]::Create((irm https://bobine.fit/install.ps1))) -Channel @C@`

@MACOS@ **macOS**: the `.dmg` of the table above; the Homebrew cask installs Stable.

@LINUX@ **Linux**: the repositories below.
"""

FAMILIES = """\
## Linux distributions

Signed repositories at [packages.bobine.fit](https://packages.bobine.fit), @L@ channel: updates arrive through the package manager of the distribution.

The binaries require glibc @G@ or newer: Debian 12, Ubuntu 22.04 LTS and RHEL 9 and their derivatives are not supported. CI installs the packages on Ubuntu 24.04 and Fedora (x86-64 and ARM64) and on Arch Linux (x86-64); other distributions use the same packages and are not tested on their own.

| Family | Distributions |
| :--- | :--- |
| Debian (APT) | Debian 13+, Ubuntu 24.04+, Linux Mint, Pop!_OS, Zorin OS, Raspberry Pi OS |
| Fedora (DNF) | Fedora, Nobara; RHEL, AlmaLinux, Rocky Linux 10+ (not tested in CI) |
| Arch (pacman) | Arch Linux and Arch Linux ARM, EndeavourOS, CachyOS, Manjaro |

### Install from the repository

Run the commands of your family in order.

Debian 13+, Ubuntu 24.04+, Linux Mint, Pop!_OS, Zorin OS (APT):

`curl -fsSL https://packages.bobine.fit/bobine.gpg | sudo gpg --dearmor -o /etc/apt/keyrings/bobine.gpg`

`echo "deb [signed-by=/etc/apt/keyrings/bobine.gpg] https://packages.bobine.fit/debian/ @C@ main" | sudo tee /etc/apt/sources.list.d/bobine.list`

`sudo apt update && sudo apt install bobine`

Fedora 41+, Nobara (DNF 5):

`sudo rpm --import https://packages.bobine.fit/bobine.gpg`

`sudo dnf config-manager addrepo --from-repofile=https://packages.bobine.fit/fedora/bobine-@C@.repo`

`sudo dnf install bobine`

Fedora 40 and older, RHEL 10+, AlmaLinux 10+, Rocky Linux 10+ (DNF 4):

`sudo rpm --import https://packages.bobine.fit/bobine.gpg`

`sudo dnf config-manager --add-repo https://packages.bobine.fit/fedora/bobine-@C@.repo`

`sudo dnf install bobine`

Arch Linux, EndeavourOS, CachyOS, Manjaro (pacman):

`curl -fsSL https://packages.bobine.fit/bobine.gpg | sudo pacman-key --add -`

`sudo pacman-key --lsign-key @FINGERPRINT@`

`printf '\\n[bobine]\\nServer = https://packages.bobine.fit/arch/@C@/$arch\\n' | sudo tee -a /etc/pacman.conf`

`sudo pacman -Syu bobine`

### Install a downloaded package

Download the package for your architecture from the table above, then run the command of your family:

`sudo apt install ./bobine_@C@_amd64.deb`

`sudo dnf install ./bobine-@C@.x86_64.rpm`

`sudo pacman -U ./bobine-@C@-x86_64.pkg.tar.zst`
"""

INTEGRITY = """\

### Check the downloaded files

`SHA256SUMS` lists the checksum of every file of the release; `SHA256SUMS.asc` is its detached signature, made with the key that also signs the package repositories (fingerprint `@SPACED@`).

`curl -fsSL https://packages.bobine.fit/bobine.gpg | gpg --import`

`gpg --verify SHA256SUMS.asc SHA256SUMS`

`sha256sum --check --ignore-missing SHA256SUMS`
"""


def changes(log: str) -> str:
    """Markdown table of the commits listed by `git log --format=%h%x09%s`."""
    rows = ["| Commit | Change |", "| :--- | :--- |"]
    for line in log.splitlines():
        commit, _, subject = line.partition("\t")
        text = html.escape(subject, quote=False).replace("|", "&#124;").replace("@", "&#64;")
        rows.append(f"| `{commit}` | {text} |")
    return "\n".join(rows) + "\n"


def render(channel: str) -> str:
    """Markdown of the download table and the installation sections for a rolling channel."""
    entry = registry.get(channel)
    if entry is None or not entry.rolling:
        raise ValueError(f"not a rolling channel: {channel}")
    label = LABELS[channel]
    base = f"https://github.com/{REPOSITORY}/releases/download/{channel}"

    def short(name: str, text: str) -> str:
        return f"[{text}]({base}/{name})"

    def row(icon: str, alt: str, platform: str, intel: str, arm: str) -> str:
        return f"| {logo(icon, alt)} **{platform}** | {intel} | {arm} |"

    arch_x86, arch_arm = f"bobine-{channel}-x86_64.pkg.tar.zst", f"bobine-{channel}-aarch64.pkg.tar.zst"
    rows = [
        row("Icons/os/windows.svg", "Windows", "Windows 10+",
            short(f"Bobine-Setup-{channel}.exe", ".exe"), short(f"Bobine-Setup-{channel}-arm64.exe", ".exe")),
        row("Icons/os/apple.svg", "macOS", "macOS 11+",
            short(f"Bobine-Intel-{channel}.dmg", "Intel"), short(f"Bobine-{channel}.dmg", "Apple Silicon")),
        row("Icons/distros/debian.svg", "Debian", "Debian 13+, Ubuntu 24.04+",
            short(f"bobine_{channel}_amd64.deb", ".deb"), short(f"bobine_{channel}_arm64.deb", ".deb")),
        row("Icons/distros/fedora.svg", "Fedora", "Fedora 39+, RHEL 10+",
            short(f"bobine-{channel}.x86_64.rpm", ".rpm"), short(f"bobine-{channel}.aarch64.rpm", ".rpm")),
        row("Icons/distros/arch.svg", "Arch Linux", "Arch Linux", short(arch_x86, "Package"), short(arch_arm, "Package")),
        row("Icons/os/android.svg", "Android", "Android 14+", "", short(f"Bobine-{channel}.apk", "APK")),
        row("Icons/os/androidtv.svg", "Android TV", "Android TV 14+", "", short(f"Bobine-TV-{channel}.apk", "APK")),
    ]
    others = [f"Windows script {short('install.ps1', 'install.ps1')}, which installs {label} with `-Channel {channel}`",
              f"signatures of the Arch packages {short(arch_x86 + '.sig', 'x86_64')} and {short(arch_arm + '.sig', 'aarch64')}",
              f"checksums {short('SHA256SUMS', 'SHA256SUMS')} and their {short('SHA256SUMS.asc', 'signature')}, described below"]

    lines = ["## Download", "", f"{label} channel.", "",
             "| Platform | Intel or AMD, 64-bit | ARM |", "| :--- | :--- | :--- |", *rows, "",
             f"Other files: {'; '.join(others)}."]
    text = "\n".join(lines) + "\n\n" + TERMINAL + "\n" + FAMILIES + INTEGRITY
    spaced = " ".join(SIGNING_FINGERPRINT[i:i + 4] for i in range(0, 40, 4))
    return (text.replace("@C@", channel).replace("@L@", label).replace("@G@", glibc_floor())
            .replace("@FINGERPRINT@", SIGNING_FINGERPRINT).replace("@SPACED@", spaced)
            .replace("@WINDOWS@", logo("Icons/tools/powershell.svg", "PowerShell"))
            .replace("@MACOS@", logo("Icons/os/apple.svg", "macOS")).replace("@LINUX@", logo("Icons/os/linux.svg", "Linux")))


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__.strip().splitlines()[-1], file=sys.stderr)
        return 2
    try:
        sys.stdout.write(changes(sys.stdin.read()) if argv[0] == "changes" else render(argv[0]))
    except ValueError as error:
        print(error, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
