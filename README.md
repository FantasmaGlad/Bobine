# Bobine

<p align="center">
  <img src="Assets/Images/LogoBanniere.png" width="440" alt="Bobine">
</p>

<p align="center">
  <b>Offline-first video playout, member kiosk, coach console and club radio for gyms and studios. No account, no telemetry.</b>
</p>

<p align="center">
  <a href="#download"><b>Downloads</b></a>,
  <a href="https://bobine.fit"><b>Website</b></a>,
  <a href="https://bobine.fit/en/commands"><b>Commands</b></a>,
  <a href="https://bobine.fit/en/api"><b>API</b></a>,
  <a href="docs/fr/README.md"><b>Français</b></a>
</p>

<p align="center">
  <img src="Assets/Images/gitlab.svg" width="16" height="16" valign="middle" alt="GitLab">&nbsp;Backup copy: <a href="https://gitlab.com/FantasmaGlad/Bobine">GitLab</a>, <a href="https://gitlab.com/FantasmaGlad/Bobine/-/releases">releases</a>
</p>

<p align="center">
  <a href="https://github.com/FantasmaGlad/Bobine/actions/workflows/ci.yml"><img src="https://github.com/FantasmaGlad/Bobine/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI"></a>
  <a href="https://github.com/FantasmaGlad/Bobine/releases/latest"><img src="https://img.shields.io/github/v/release/FantasmaGlad/Bobine?label=Release&color=brightgreen" alt="Release"></a>
  <a href="https://github.com/FantasmaGlad/Bobine/releases"><img src="https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2FFantasmaGlad%2Fbobine-packages%2Fcompteurs%2Ftotal.json" alt="Downloads"></a>
</p>

---

## Download

Stable 6.0.0. Other versions: [releases](https://github.com/FantasmaGlad/Bobine/releases).

| Platform | Intel or AMD, 64-bit | ARM |
| :--- | :--- | :--- |
| <img src="Assets/Icons/os/windows.svg" width="20" height="20" valign="middle" alt="Windows">&nbsp;**Windows&nbsp;10+** | [Installer](https://github.com/FantasmaGlad/Bobine/releases/download/V6.0.0/Bobine-Setup-6.0.0.exe) | [Installer](https://github.com/FantasmaGlad/Bobine/releases/download/V6.0.0/Bobine-Setup-6.0.0-arm64.exe) |
| <img src="Assets/Icons/os/apple.svg" width="20" height="20" valign="middle" alt="macOS">&nbsp;**macOS&nbsp;11+** |  | [Apple&nbsp;Silicon](https://github.com/FantasmaGlad/Bobine/releases/download/V6.0.0/Bobine-6.0.0.dmg) |
| <img src="Assets/Icons/distros/debian.svg" width="20" height="20" valign="middle" alt="Debian">&nbsp;**Debian&nbsp;13+, Ubuntu&nbsp;24.04+** | [.deb](https://github.com/FantasmaGlad/Bobine/releases/download/V6.0.0/bobine_6.0.0_amd64.deb) | [.deb](https://github.com/FantasmaGlad/Bobine/releases/download/V6.0.0/bobine_6.0.0_arm64.deb) |
| <img src="Assets/Icons/distros/fedora.svg" width="20" height="20" valign="middle" alt="Fedora">&nbsp;**Fedora&nbsp;39+, RHEL&nbsp;10+** | [.rpm](https://github.com/FantasmaGlad/Bobine/releases/download/V6.0.0/bobine-6.0.0-1.x86_64.rpm) | [.rpm](https://github.com/FantasmaGlad/Bobine/releases/download/V6.0.0/bobine-6.0.0-1.aarch64.rpm) |
| <img src="Assets/Icons/distros/arch.svg" width="20" height="20" valign="middle" alt="Arch Linux">&nbsp;**Arch&nbsp;Linux** | [Package](https://github.com/FantasmaGlad/Bobine/releases/download/V6.0.0/bobine-6.0.0-1-x86_64.pkg.tar.zst) | [Package](https://github.com/FantasmaGlad/Bobine/releases/download/V6.0.0/bobine-6.0.0-1-aarch64.pkg.tar.zst) |
| <img src="Assets/Icons/os/android.svg" width="20" height="20" valign="middle" alt="Android">&nbsp;**Android&nbsp;14+** |  | [APK](https://github.com/FantasmaGlad/Bobine/releases/download/V6.0.0/Bobine-6.0.0.apk) |
| <img src="Assets/Icons/os/androidtv.svg" width="20" height="20" valign="middle" alt="Android TV">&nbsp;**Android&nbsp;TV&nbsp;14+** |  | [APK](https://github.com/FantasmaGlad/Bobine/releases/download/V6.0.0/Bobine-TV-6.0.0.apk) |

Also runs on recent versions of: <img src="Assets/Icons/distros/linuxmint.svg" width="16" height="16" valign="middle" alt="Linux Mint"> Linux Mint, <img src="Assets/Icons/distros/popos.svg" width="16" height="16" valign="middle" alt="Pop!_OS"> Pop!_OS, <img src="Assets/Icons/distros/zorin.svg" width="16" height="16" valign="middle" alt="Zorin OS"> Zorin OS, <img src="Assets/Icons/distros/raspberrypi.svg" width="16" height="16" valign="middle" alt="Raspberry Pi OS"> Raspberry Pi OS, <img src="Assets/Icons/distros/nobara.svg" width="16" height="16" valign="middle" alt="Nobara"> Nobara, <img src="Assets/Icons/distros/rhel.svg" width="16" height="16" valign="middle" alt="RHEL"> RHEL, <img src="Assets/Icons/distros/almalinux.svg" width="16" height="16" valign="middle" alt="AlmaLinux"> AlmaLinux, <img src="Assets/Icons/distros/rockylinux.svg" width="16" height="16" valign="middle" alt="Rocky Linux"> Rocky Linux, <img src="Assets/Icons/distros/endeavouros.svg" width="16" height="16" valign="middle" alt="EndeavourOS"> EndeavourOS, <img src="Assets/Icons/distros/cachyos.svg" width="16" height="16" valign="middle" alt="CachyOS"> CachyOS, <img src="Assets/Icons/distros/manjaro.svg" width="16" height="16" valign="middle" alt="Manjaro"> Manjaro.

## Install from a terminal

Each command installs Stable.

| System | Command |
| :--- | :--- |
| <img src="Assets/Icons/tools/powershell.svg" width="20" height="20" valign="middle" alt="PowerShell">&nbsp;**Windows** | `irm https://bobine.fit/install.ps1 \| iex` |
| <img src="Assets/Icons/tools/homebrew.svg" width="20" height="20" valign="middle" alt="Homebrew">&nbsp;**macOS** | `brew install --cask fantasmaglad/bobine/bobine` |
| <img src="Assets/Icons/os/linux.svg" width="20" height="20" valign="middle" alt="Linux">&nbsp;**Linux** | [packages.bobine.fit](https://packages.bobine.fit) |

Verifying a download: [SECURITY.md](docs/SECURITY.md#verification).

## Update channels

Switchable at any time in **Settings, Software Updates**.

| Channel | Published | Use |
| :--- | :--- | :--- |
| <img src="Assets/Images/Versions/Stable-cropped-1024.png" width="20" height="20" valign="middle" alt="Stable">&nbsp;[**Stable**](https://github.com/FantasmaGlad/Bobine/releases/latest) | tagged releases (`V6.0.0`) | production |
| <img src="Assets/Images/Versions/Beta-cropped-1024.png" width="20" height="20" valign="middle" alt="Beta">&nbsp;[**Beta**](https://github.com/FantasmaGlad/Bobine/releases/tag/beta) | curated batches | pre-release testing |
| <img src="Assets/Images/Versions/Canary-cropped-1024.png" width="20" height="20" valign="middle" alt="Canary">&nbsp;[**Canary**](https://github.com/FantasmaGlad/Bobine/releases/tag/canary) | every push to `main` | latest changes |

## License

[GNU AGPL-3.0](LICENSE).

Report a vulnerability as described in [SECURITY.md](docs/SECURITY.md). Contributions: [CONTRIBUTING.md](docs/CONTRIBUTING.md), [CODE_OF_CONDUCT.md](docs/CODE_OF_CONDUCT.md).

## Related websites

| Website | Content |
| :--- | :--- |
| <img src="Assets/Images/logo_bobine_icon.png" width="20" height="20" valign="middle" alt="">&nbsp;**[bobine.fit](https://bobine.fit)** | website |
| <img src="https://raw.githubusercontent.com/FantasmaGlad/bobine-collaboration/main/docs/icons/bobine-collaboration.png" width="20" height="20" valign="middle" alt="">&nbsp;**[docs.bobine.fit](https://docs.bobine.fit)** | documentation |
| <img src="Assets/Images/logo_bobine_icon.png" width="20" height="20" valign="middle" alt="">&nbsp;**[packages.bobine.fit](https://packages.bobine.fit)** | Linux packages |
| <img src="Assets/Images/logo_bobine_icon.png" width="20" height="20" valign="middle" alt="">&nbsp;**[security.bobine.fit](https://security.bobine.fit)** | security contact |

## Related repositories

| Repository | Content |
| :--- | :--- |
| <img src="Assets/Images/logo_bobine_icon.png" width="20" height="20" valign="middle" alt="Bobine">&nbsp;**[Bobine](https://github.com/FantasmaGlad/Bobine)** | application |
| <img src="Assets/Images/logo_bobine_icon.png" width="20" height="20" valign="middle" alt="BobineWeb">&nbsp;**[BobineWeb](https://github.com/FantasmaGlad/BobineWeb)** | website |
| <img src="Assets/Images/logo_bobine_icon.png" width="20" height="20" valign="middle" alt="bobine-packages">&nbsp;**[bobine-packages](https://github.com/FantasmaGlad/bobine-packages)** | Linux package repositories |
| <img src="Assets/Images/logo_bobine_icon.png" width="20" height="20" valign="middle" alt="homebrew-bobine">&nbsp;**[homebrew-bobine](https://github.com/FantasmaGlad/homebrew-bobine)** | macOS Homebrew tap |
| <img src="Assets/Images/logo_bobine_icon.png" width="20" height="20" valign="middle" alt="bobine-security">&nbsp;**[bobine-security](https://github.com/FantasmaGlad/bobine-security)** | security contact page |
| <img src="https://raw.githubusercontent.com/FantasmaGlad/bobine-collaboration/main/docs/icons/bobine-collaboration.png" width="20" height="20" valign="middle" alt="bobine-collaboration">&nbsp;**[bobine-collaboration](https://github.com/FantasmaGlad/bobine-collaboration)** | documentation and work tracking |
