<div align="center">

# Paneless 2000

**by [Virtastic](https://virtastic.app)**

**The desktop of the year 2000, on a Linux system of today.**<br>
Xubuntu 26.04 underneath, rebuilt window by window to look and work like the classic. Tuned for the Google Pixelbook 2017.

[![Made by Virtastic](https://img.shields.io/badge/made%20by-Virtastic-0a246a?style=for-the-badge)](https://virtastic.app)
[![Download ISO](https://img.shields.io/badge/download-ISO-3a6ea5?style=for-the-badge)](https://github.com/Virtastic/paneless2000/releases/latest)
[![Documentation](https://img.shields.io/badge/read-the%20docs-2e7d32?style=for-the-badge)](docs/README.md)
[![Discord](https://img.shields.io/badge/Discord-join%20the%20server-5865F2?style=for-the-badge&logo=discord&logoColor=white)](https://discord.gg/PzFfDkbSue)
[![License: AGPL-3.0](https://img.shields.io/badge/license-AGPL--3.0-a6192e?style=for-the-badge)](LICENSE)

[![Base: Xubuntu 26.04.1](https://img.shields.io/badge/base-Xubuntu%2026.04.1-0044aa)](https://xubuntu.org)
[![Architecture: x86-64](https://img.shields.io/badge/architecture-x86--64-555555)](#what-you-need)
[![Firmware: UEFI](https://img.shields.io/badge/firmware-UEFI-555555)](#what-you-need)
[![Tuned for: Pixelbook 2017](https://img.shields.io/badge/tuned%20for-Pixelbook%202017-555555)](#what-you-need)
[![Desktop: Xfce 4.20](https://img.shields.io/badge/desktop-Xfce%204.20-2284f2)](https://xfce.org)
[![Not affiliated with Microsoft](https://img.shields.io/badge/Microsoft-not%20affiliated-lightgrey)](#not-affiliated-with-microsoft)

**[Website](https://virtastic.app) · [Discord](https://discord.gg/PzFfDkbSue) · [Documentation](docs/README.md) · [Changelog](docs/changelog.md)**

[Tour](#take-the-tour) · [What works](#nothing-is-fake) · [Download](#download) · [Install](#install) · [Update](#update) · [Build](#build-it-yourself) · [Help](#help-and-community) · [License](#license)

<img src="repo/media/desktop.png" width="900" alt="The desktop with the cascading Start menu, a My Documents window and Calculator">

</div>

> [!IMPORTANT]
> **Paneless 2000 is not a Microsoft product.** It is an independent project by Virtastic. It is not affiliated with, authorized,
> sponsored, endorsed or supported by Microsoft Corporation. [Read the full notice](#not-affiliated-with-microsoft).

> [!WARNING]
> **This repository is private, and has to stay so in its present form.** The branch `windows-2000` and the ISO made from it contain
> artwork, icons, sounds, texts and fonts that belong to Microsoft. The license below does not cover them, and nobody
> may publish them or pass them on.

## What it is

Paneless 2000 takes the stock Xubuntu ISO and turns it into a new one that you can try from a USB stick and install. The kernel, the
drivers, the security updates and the package system stay Ubuntu's. Everything you see and click is rebuilt: start-up, logon, desktop,
taskbar, Start menu, folder windows, Control Panel, administrative tools, accessories, sounds and message boxes.

It is not a theme laid over a Linux desktop. Windows are laid out from the original measurements and compared with real screenshots, side by side.

<div align="center">

<img src="repo/media/tour.gif" width="800" alt="Animation: starting up, logging on, opening the Start menu">

*From start-up to the Start menu*

</div>

## Take the tour

All pictures were taken on the running system at the Pixelbook's own resolution, 2400x1600.

### Start, log on, shut down

| Logging on | Shutting down |
|---|---|
| <img width="440" src="repo/media/logon.png" alt="The Log On to Windows box with user name and password"> | <img width="440" src="repo/media/shut-down.png" alt="The Shut Down Windows box"> |

### Files and settings

| Folder windows with thumbnails and web view | Control Panel and Display Properties |
|---|---|
| <img width="440" src="repo/media/folders.png" alt="The My Pictures folder with thumbnails and the web view on the left"> | <img width="440" src="repo/media/control-panel.png" alt="Control Panel with Display Properties in front"> |

### Internet and mail

Firefox is the browser and Thunderbird the mail program. Both wear the classic layout, and both stay current with security updates.

| Today's web in the classic frame | Mail, news and contacts |
|---|---|
| <img width="440" src="repo/media/internet-explorer.png" alt="The browser in its classic layout showing xubuntu.org"> | <img width="440" src="repo/media/outlook-express.png" alt="The mail program in its classic layout with folders and contacts"> |

### Office

LibreOffice with the menus, toolbars and dialogs of its time. It opens and saves `.doc`, `.xls` and `.ppt`, and the newer formats too.

| Word processor and spreadsheet | Presentations |
|---|---|
| <img width="440" src="repo/media/word-excel.png" alt="A newsletter in the word processor and a budget in the spreadsheet"> | <img width="440" src="repo/media/powerpoint.png" alt="An empty title slide in the presentation program"> |

### Programs for Windows

Double-click an `.exe` or `.msi` and its own Setup opens. The program then appears in the Start menu and in Add/Remove Programs, and leaves again
from there. Wine does the work and does not show itself. Many programs run, not all.

| 7-Zip and PuTTY installed, Notepad++ on its way | Paint and Notepad |
|---|---|
| <img width="440" src="repo/media/windows-programs.png" alt="Add/Remove Programs listing 7-Zip and PuTTY, with the Setup of Notepad++ in front"> | <img width="440" src="repo/media/accessories.png" alt="A picture in Paint and a to-do list in Notepad"> |

### Under the hood

| Services and Device Manager | Command Prompt and Task Manager |
|---|---|
| <img width="440" src="repo/media/administration.png" alt="Services with Device Manager in front"> | <img width="440" src="repo/media/command-prompt.png" alt="A Command Prompt with ipconfig and dir, and Task Manager's Performance page"> |

### Updates and games

| Real Ubuntu updates, picked from the classic page | Solitaire, FreeCell and Minesweeper |
|---|---|
| <img width="440" src="repo/media/windows-update.png" alt="Windows Update listing the updates it found"> | <img width="440" src="repo/media/games.png" alt="Solitaire, FreeCell and Minesweeper"> |

## Nothing is fake

Every control drives the real system underneath. A control with nothing behind it is greyed out.

| You use | What really happens |
|---|---|
| Services, Event Viewer | systemd's services, the system journal |
| Disk Management, Device Manager | the real disks and hardware |
| Users and Passwords | real accounts. Changes ask for your password every time |
| Network and Dial-up Connections, tray icons | NetworkManager and Bluetooth |
| Sharing a folder, Map Network Drive | Samba and network drives. File sharing stays off until you share something |
| Windows Update | updates from Ubuntu, Snap, Flatpak and firmware makers |
| Add/Remove Programs | Windows programs, `.deb`, AppImage, Flatpak and Snap in one list |
| Printers, Scheduled Tasks | CUPS, systemd timers |
| Command Prompt | `dir`, `ipconfig`, `net`, `ping` and many more, on real folders and connections |

The complete list, function by function, is in [Features](docs/features.md).

**Made for the Pixelbook 2017:** sharp at 2400x1600 and 200 %, safe speaker levels, touch, pen and tablet mode, sleep and battery
tuning. These parts switch on only on that machine, so the same ISO runs on other PCs and in a virtual machine.

**28 more games:** `install-games` sets up engines for classic strategy, simulation, role-playing and shooter games, each with its icon and
sorted by genre. No game data is included: you add your own copies.

### Good to know

- Windows programs that need their own drivers, or have copy protection, do not run.
- Most tests run in virtual machines. The Pixelbook itself has had less testing.
- Steam, Discord and other programs you add keep their own look.

## What you need

| | |
|---|---|
| Computer | 64-bit PC (x86-64) with UEFI. Tuned for the Google Pixelbook 2017 ("eve") with MrChromebox UEFI firmware |
| Memory | 4 GB or more |
| Disk | 25 GB or more. Setup can erase the whole disk: back up first |
| USB stick | 8 GB or more. Writing the image erases it |
| Virtual machine | QEMU/KVM with UEFI is what the tests use. UTM on a Mac works by emulation and is slow |

## Download

One line gets the newest version, joins its two parts (GitHub takes files up to 2 GB) and checks the result. It needs 5.6 GB of free space
and the [GitHub command line](https://cli.github.com), signed in once with `gh auth login`.

**Linux**

```bash
gh release download -R Virtastic/paneless2000 -p '*.iso.part*' -p SHA256SUMS --clobber && cat paneless2000-amd64.iso.part* > paneless2000-amd64.iso && sha256sum -c --ignore-missing SHA256SUMS && rm paneless2000-amd64.iso.part*
```

**Windows** (PowerShell)

```powershell
gh release download -R Virtastic/paneless2000 -p '*.iso.part*' -p SHA256SUMS --clobber; cmd /c copy /y /b paneless2000-amd64.iso.part1+paneless2000-amd64.iso.part2 paneless2000-amd64.iso; if ((Get-FileHash paneless2000-amd64.iso).Hash -eq (Get-Content SHA256SUMS -TotalCount 1).Split(' ')[0]) {del paneless2000-amd64.iso.part*; 'OK'} else {'DAMAGED: download it again'}
```

`OK` at the end means that `paneless2000-amd64.iso` is complete and undamaged.

<details>
<summary><b>Without the GitHub command line</b></summary>

These work for everybody as soon as the repository is public. While it is private, GitHub answers "404".

Linux:

```bash
curl -fL --remote-name-all "https://github.com/Virtastic/paneless2000/releases/latest/download/{paneless2000-amd64.iso.part1,paneless2000-amd64.iso.part2,SHA256SUMS}" && cat paneless2000-amd64.iso.part* > paneless2000-amd64.iso && sha256sum -c --ignore-missing SHA256SUMS && rm paneless2000-amd64.iso.part*
```

Windows (PowerShell):

```powershell
curl.exe -fL --remote-name-all "https://github.com/Virtastic/paneless2000/releases/latest/download/{paneless2000-amd64.iso.part1,paneless2000-amd64.iso.part2,SHA256SUMS}"; cmd /c copy /y /b paneless2000-amd64.iso.part1+paneless2000-amd64.iso.part2 paneless2000-amd64.iso; if ((Get-FileHash paneless2000-amd64.iso).Hash -eq (Get-Content SHA256SUMS -TotalCount 1).Split(' ')[0]) {del paneless2000-amd64.iso.part*; 'OK'} else {'DAMAGED: download it again'}
```

</details>

<details>
<summary><b>By hand, or on a Mac</b></summary>

1. Get both parts and `SHA256SUMS` from the **[Releases page](https://github.com/Virtastic/paneless2000/releases)**. While the repository is private, you have
   to be signed in to GitHub with an account that has access.
2. Join the parts. Linux and macOS: `cat paneless2000-amd64.iso.part1 paneless2000-amd64.iso.part2 > paneless2000-amd64.iso`. Windows (Command Prompt):
   `copy /b paneless2000-amd64.iso.part1 + paneless2000-amd64.iso.part2 paneless2000-amd64.iso`
3. Check the result: the number has to be the same as in the first line of `SHA256SUMS`.

| System | Command |
|---|---|
| Linux | `sha256sum paneless2000-amd64.iso` |
| macOS | `shasum -a 256 paneless2000-amd64.iso` |
| Windows | `certutil -hashfile paneless2000-amd64.iso SHA256` |

</details>

## Install

1. Write the ISO to a USB stick with [balenaEtcher](https://etcher.balena.io), Rufus (in DD mode) or `dd`. **This erases the stick.**
2. Start the computer from the stick. The desktop opens without changing anything on the disk, so you can try it first.
3. Open **Windows 2000 Setup** on the desktop and follow the pages. Nothing is written before the last question.
4. Restart, remove the stick and log on. The first start takes a little longer.
5. For the games, open a Command Prompt and type `install-games`.

The documentation has every step in detail:

| | |
|---|---|
| Pixelbook firmware, backup | [Before you start](docs/before.md) |
| Writing the stick on Windows, macOS and Linux | [Make the USB stick](docs/usb.md) |
| Setup, page by page | [Install it](docs/install.md) |
| Sound, touch, sleep, and what to do if it does not start | [First boot on the Pixelbook](docs/first-boot.md) |
| Importing your own games | [Add the games](docs/games.md) |
| Windows programs, Office, Gmail | [Programs, mail and updates](docs/programs.md) |

To read it without internet, download [`guide/GUIDE.html`](guide/GUIDE.html) and open it in a browser: it is one file with everything in it.

## Update

An installed machine does not have to be set up again. Each release has a file `Windows2000-Update-N.deb`:

1. Download the newest one. It contains everything from the earlier updates.
2. Double-click it and follow the wizard. It asks for your password and restarts at the end.
3. It can be taken off again in Add/Remove Programs.

Ubuntu's own security updates arrive separately, through Windows Update in the Start menu.

## Build it yourself

You need a Linux PC with root rights, about 30 GB of free space in `/var/tmp`, an internet connection, and `unsquashfs`, `mksquashfs`,
`xorriso`, `git`, `cpio`, `rsync`, `python3` and `curl`.

1. Download `xubuntu-26.04.1-desktop-amd64.iso` from [xubuntu.org](https://xubuntu.org) and check its checksum.
2. Clone this branch and prepare it once. This gets Wine Mono and Wine Gecko (185 MB) from dl.winehq.org, checked against `wine/ADDONS.sha256`:

   ```bash
   git clone -b windows-2000 https://github.com/Virtastic/paneless2000.git
   cd paneless2000
   repo/prepare-clone.sh
   ```

3. Build:

   ```bash
   sudo ./build.sh path/to/xubuntu-26.04.1-desktop-amd64.iso path/to/paneless2000-amd64.iso
   ```

4. Test the result in a virtual machine. `static.sh` needs `binutils`; `boot.py` needs QEMU, OVMF, access to `/dev/kvm` and a Python with
   Pillow (`SMOKE_PYTHON=/path/to/python`):

   ```bash
   qa/smoke/static.sh path/to/paneless2000-amd64.iso
   qa/smoke/boot.py path/to/paneless2000-amd64.iso
   ```

The parts of the project, the rules, the tests and how a release is made: **[Developing Paneless 2000](docs/developing.md)**.

## Help and community

| | |
|---|---|
| Questions, ideas, screenshots | **[Virtastic on Discord](https://discord.gg/PzFfDkbSue)** |
| Faults | [Issues](https://github.com/Virtastic/paneless2000/issues). Say which release you use, what you did and what you saw |
| Security holes | [Report them privately](.github/SECURITY.md), never in an issue |
| Taking part | [Contributing](.github/CONTRIBUTING.md) |
| Everything else from Virtastic | **[virtastic.app](https://virtastic.app)** |
| News and videos | [YouTube](https://www.youtube.com/@Virtastic-Apps) · [Reddit](https://www.reddit.com/r/virtastic) |
| Support the work | [Patreon](https://www.patreon.com/virtastic) · [Ko-fi](https://ko-fi.com/virtastic) |

The Discord server is public. While this repository is private, do not post the ISO, update files or links to them there.

## Not affiliated with Microsoft

Paneless 2000 is an independent project by Virtastic. **It is not affiliated with, associated with, authorized, sponsored, endorsed,
certified or supported by Microsoft Corporation or any of its subsidiaries.**

Microsoft, Windows, Windows 2000, Internet Explorer, Outlook, Word, Excel and PowerPoint are trademarks of the Microsoft group of
companies. They are used here only to describe what the project looks like and works with. All other names belong to their owners:
Google and Pixelbook to Google LLC, Ubuntu and Xubuntu to Canonical Ltd., Firefox and Thunderbird to the Mozilla Foundation,
LibreOffice to The Document Foundation. None of them is connected with this project either.

Paneless 2000 is not Windows and does not contain Windows itself. From release 13 on, the ISO holds six Microsoft runtime libraries (Visual Basic 5 and 6,
MFC) that older programs need. They come from the owner's own CD, and are not in this repository. Do not ask Microsoft for support, and do not enter a Windows product key anywhere in it.

## License

Copyright © 2026 Virtastic.

Virtastic's own code is under the **[GNU Affero General Public License, version 3 only](LICENSE)** (AGPL-3.0-only). In short: you may use, study, change and share it,
but whoever passes it on, or offers a changed version over a network, has to give the complete source code under the same license. There is no warranty.

**The license does not cover everything here.** Microsoft's material stays Microsoft's, and parts from other projects keep their own licenses.
[NOTICE.md](NOTICE.md) says which is which.

---

<div align="center">

**Paneless 2000** · made by [Virtastic](https://virtastic.app) · [Discord](https://discord.gg/PzFfDkbSue) · not affiliated with Microsoft

</div>
