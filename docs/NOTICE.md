# Third-party components and names

The code and documentation of Bobine are under the [MIT license](../LICENSE). Releases up to V7.1.0 are under AGPL-3.0-or-later and stay under it.

## Bundled components

The installers contain components that keep their own licenses. Most are permissive (MIT, BSD, Apache-2.0) and require their notice to be kept. The components below also require access to their source code.

| Component | Where | License and source |
| :--- | :--- | :--- |
| FFmpeg, with x264 and x265 | Windows | GPL-3.0-or-later: [FFmpeg](https://github.com/FFmpeg/FFmpeg/commit/4811625b5f), [build scripts and library versions](https://github.com/BtbN/FFmpeg-Builds/tree/autobuild-2026-10-31-12-59) |
| FFmpeg | Android | LGPL-2.1-or-later: [FFmpeg 8.1.1](https://ffmpeg.org/releases/ffmpeg-8.1.1.tar.xz), [build script](../android/scripts/provision_ffmpeg.sh) |
| GNU Readline | Linux | GPL-3.0-or-later: [Ubuntu source package](https://launchpad.net/ubuntu/+source/readline) |
| GCC runtime libraries | Linux | GPL-3.0-or-later with the GCC Runtime Library Exception 3.1: [Ubuntu source package](https://launchpad.net/ubuntu/+source/gcc-14) |
| zeroconf | every platform | LGPL-2.1-or-later: [python-zeroconf](https://github.com/python-zeroconf/python-zeroconf) |
| pystray | Windows, macOS, Linux | LGPL-3.0-or-later: [pystray](https://github.com/moses-palmer/pystray) |
| python-xlib | Linux | LGPL-2.1-or-later: [python-xlib](https://github.com/python-xlib/python-xlib) |
| option-ext | macOS | MPL-2.0: [option-ext](https://github.com/soc/option-ext) |

The Python versions are pinned in [constraints-desktop.txt](../backend/constraints-desktop.txt) and [requirements.txt](../android/app/requirements.txt). The Windows installer also contains Microsoft C runtime files, under the redistribution terms of Microsoft.

Bobine runs FFmpeg as a separate program and is not linked with it. The Linux packages use the FFmpeg of the distribution. The macOS image contains no FFmpeg.

Commercial redistribution is allowed. Whoever redistributes an installer, modified or not, provides the license texts and the source code of the components above. A closed product built on Bobine also lets its users replace the LGPL components. A component that is removed brings no obligation.

## Name and images

The MIT license does not cover the Bobine name, logos and mascots, including the image files of this repository.

| Use | Condition |
| :--- | :--- |
| Unmodified copy of Bobine | name and images included, no permission needed, for example in a Linux distribution, an application store or a mirror |
| Modified version distributed to others | another name and other images |
| Statement of origin | naming Bobine to say where a work comes from is allowed |

Third-party names and logos belong to their owners and identify their products only.
