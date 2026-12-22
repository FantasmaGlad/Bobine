# Bobine

<p align="center">
  <img src="../../Assets/Images/LogoBanniere.png" width="440" alt="Bobine">
</p>

<p align="center">
  <b>Régie vidéo hors ligne, borne adhérents, pupitre coach et radio pour salles de sport et studios. Sans compte, aucune télémétrie.</b>
</p>

<p align="center">
  <a href="#téléchargement"><b>Téléchargements</b></a>,
  <a href="https://bobine.fit/fr"><b>Site</b></a>,
  <a href="https://bobine.fit/fr/commandes"><b>Commandes</b></a>,
  <a href="https://bobine.fit/fr/api"><b>API</b></a>,
  <a href="../../README.md"><b>English</b></a>
</p>

<p align="center">
  <img src="../../Assets/Images/gitea.svg" width="16" height="16" valign="middle" alt="Gitea">&nbsp;Copie de secours : <a href="https://gitea.com/FantasmaGlad/Bobine">Gitea</a>, <a href="https://gitea.com/FantasmaGlad/Bobine/releases">releases</a>
</p>

<p align="center">
  <a href="https://github.com/FantasmaGlad/Bobine/actions/workflows/ci.yml"><img src="https://github.com/FantasmaGlad/Bobine/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI"></a>
  <a href="https://github.com/FantasmaGlad/Bobine/releases/latest"><img src="https://img.shields.io/github/v/release/FantasmaGlad/Bobine?label=Version&color=brightgreen" alt="Version"></a>
  <a href="https://github.com/FantasmaGlad/Bobine/releases"><img src="https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2FFantasmaGlad%2Fbobine-packages%2Fcompteurs%2Ftotal.json&label=T%C3%A9l%C3%A9chargements" alt="Téléchargements"></a>
  <a href="https://www.bestpractices.dev/fr/projects/18322"><img src="https://www.bestpractices.dev/projects/18322/badge" alt="OpenSSF Best Practices"></a>
</p>

---

## Ce que fait Bobine

Bobine diffuse les vidéos et la musique d'une salle de sport ou d'un studio depuis une seule machine du réseau local. Il pilote les écrans et le son des salles, et joue sans connexion à Internet.

Les cours enregistrés démarrent à la main ou selon un planning. Le coach suit un écran avec minuteur, les adhérents choisissent une vidéo sur une borne, et entre les cours les écrans affichent des images pendant qu'une radio diffuse musique et annonces.

Un téléphone, une tablette ou un ordinateur du réseau pilote l'ensemble depuis son navigateur, et la commande `bobine` fait de même depuis un terminal.

Internet ne sert qu'à télécharger Bobine et ses mises à jour. Sous Linux, Windows et macOS, une mise à jour ne s'installe qu'une fois sa signature vérifiée.

## Téléchargement

Version Stable 7.1.1. Autres versions : [releases](https://github.com/FantasmaGlad/Bobine/releases).

| Plateforme | Intel ou AMD, 64 bits | ARM |
| :--- | :--- | :--- |
| <img src="../../Assets/Icons/os/windows.svg" width="20" height="20" valign="middle" alt="Windows"> **Windows 10+** | [.exe](https://github.com/FantasmaGlad/Bobine/releases/download/V7.1.1/Bobine-Setup-7.1.1.exe) | [.exe](https://github.com/FantasmaGlad/Bobine/releases/download/V7.1.1/Bobine-Setup-7.1.1-arm64.exe) |
| <img src="../../Assets/Icons/os/apple.svg" width="20" height="20" valign="middle" alt="macOS"> **macOS 11+** | [Intel](https://github.com/FantasmaGlad/Bobine/releases/download/V7.1.1/Bobine-Intel-7.1.1.dmg) | [Apple Silicon](https://github.com/FantasmaGlad/Bobine/releases/download/V7.1.1/Bobine-7.1.1.dmg) |
| <img src="../../Assets/Icons/distros/debian.svg" width="20" height="20" valign="middle" alt="Debian"> **Debian 13+, Ubuntu 24.04+** | [.deb](https://github.com/FantasmaGlad/Bobine/releases/download/V7.1.1/bobine_7.1.1_amd64.deb) | [.deb](https://github.com/FantasmaGlad/Bobine/releases/download/V7.1.1/bobine_7.1.1_arm64.deb) |
| <img src="../../Assets/Icons/distros/fedora.svg" width="20" height="20" valign="middle" alt="Fedora"> **Fedora 39+, RHEL 10+** | [.rpm](https://github.com/FantasmaGlad/Bobine/releases/download/V7.1.1/bobine-7.1.1-1.x86_64.rpm) | [.rpm](https://github.com/FantasmaGlad/Bobine/releases/download/V7.1.1/bobine-7.1.1-1.aarch64.rpm) |
| <img src="../../Assets/Icons/distros/arch.svg" width="20" height="20" valign="middle" alt="Arch Linux"> **Arch Linux** | [Paquet](https://github.com/FantasmaGlad/Bobine/releases/download/V7.1.1/bobine-7.1.1-1-x86_64.pkg.tar.zst) | [Paquet](https://github.com/FantasmaGlad/Bobine/releases/download/V7.1.1/bobine-7.1.1-1-aarch64.pkg.tar.zst) |
| <img src="../../Assets/Icons/os/android.svg" width="20" height="20" valign="middle" alt="Android"> **Android 14+** | [APK](https://github.com/FantasmaGlad/Bobine/releases/download/V7.1.1/Bobine-7.1.1.apk) | [APK](https://github.com/FantasmaGlad/Bobine/releases/download/V7.1.1/Bobine-7.1.1.apk) |
| <img src="../../Assets/Icons/os/androidtv.svg" width="20" height="20" valign="middle" alt="Android TV"> **Android TV 14+** |  | [APK](https://github.com/FantasmaGlad/Bobine/releases/download/V7.1.1/Bobine-TV-7.1.1.apk) |

Fonctionne aussi sur les versions récentes de : <img src="../../Assets/Icons/distros/linuxmint.svg" width="16" height="16" valign="middle" alt="Linux Mint"> Linux Mint, <img src="../../Assets/Icons/distros/popos.svg" width="16" height="16" valign="middle" alt="Pop!_OS"> Pop!_OS, <img src="../../Assets/Icons/distros/zorin.svg" width="16" height="16" valign="middle" alt="Zorin OS"> Zorin OS, <img src="../../Assets/Icons/distros/raspberrypi.svg" width="16" height="16" valign="middle" alt="Raspberry Pi OS"> Raspberry Pi OS, <img src="../../Assets/Icons/distros/nobara.svg" width="16" height="16" valign="middle" alt="Nobara"> Nobara, <img src="../../Assets/Icons/distros/rhel.svg" width="16" height="16" valign="middle" alt="RHEL"> RHEL, <img src="../../Assets/Icons/distros/almalinux.svg" width="16" height="16" valign="middle" alt="AlmaLinux"> AlmaLinux, <img src="../../Assets/Icons/distros/rockylinux.svg" width="16" height="16" valign="middle" alt="Rocky Linux"> Rocky Linux, <img src="../../Assets/Icons/distros/endeavouros.svg" width="16" height="16" valign="middle" alt="EndeavourOS"> EndeavourOS, <img src="../../Assets/Icons/distros/cachyos.svg" width="16" height="16" valign="middle" alt="CachyOS"> CachyOS, <img src="../../Assets/Icons/distros/manjaro.svg" width="16" height="16" valign="middle" alt="Manjaro"> Manjaro.

## Installer depuis un terminal

Chaque commande installe la version Stable.

<img src="../../Assets/Icons/tools/powershell.svg" width="20" height="20" valign="middle" alt="PowerShell"> **Windows** : `irm https://bobine.fit/install.ps1 | iex`

<img src="../../Assets/Icons/tools/homebrew.svg" width="20" height="20" valign="middle" alt="Homebrew"> **macOS** : `brew install --cask fantasmaglad/bobine/bobine`

<img src="../../Assets/Icons/os/linux.svg" width="20" height="20" valign="middle" alt="Linux"> **Linux** : [packages.bobine.fit](https://packages.bobine.fit/fr/)

Vérifier un téléchargement : [SECURITY.md](SECURITY.md#vérification).

## Canaux de mise à jour

Commutables à tout moment dans **Réglages, Mises à jour**.

| Canal | Publié | Usage |
| :--- | :--- | :--- |
| <img src="../../Assets/Images/Versions/Stable-cropped-1024.png" width="20" height="20" valign="middle" alt="Stable"> [**Stable**](https://github.com/FantasmaGlad/Bobine/releases/latest) | versions taguées, `V7.1.1` | production |
| <img src="../../Assets/Images/Versions/Beta-cropped-1024.png" width="20" height="20" valign="middle" alt="Bêta"> [**Bêta**](https://github.com/FantasmaGlad/Bobine/releases/tag/beta) | lots choisis | tests avant Stable |
| <img src="../../Assets/Images/Versions/Canary-cropped-1024.png" width="20" height="20" valign="middle" alt="Canary"> [**Canary**](https://github.com/FantasmaGlad/Bobine/releases/tag/canary) | chaque push sur `main` | derniers ajouts |

## Licence

[MIT](../../LICENSE). Composants livrés et nom Bobine : [NOTICE.md](../NOTICE.md).

Signaler une vulnérabilité : [SECURITY.md](SECURITY.md). Contribuer : [CONTRIBUTING.md](CONTRIBUTING.md), [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

## Sites liés

[bobine.fit](https://bobine.fit/fr), [docs.bobine.fit](https://docs.bobine.fit), [packages.bobine.fit](https://packages.bobine.fit/fr/), [security.bobine.fit](https://security.bobine.fit/fr/)

## Dépôts liés

[Bobine](https://github.com/FantasmaGlad/Bobine), [BobineWeb](https://github.com/FantasmaGlad/BobineWeb), [bobine-packages](https://github.com/FantasmaGlad/bobine-packages), [homebrew-bobine](https://github.com/FantasmaGlad/homebrew-bobine), [bobine-security](https://github.com/FantasmaGlad/bobine-security), [bobine-collaboration](https://github.com/FantasmaGlad/bobine-collaboration)
