# Notice

Paneless 2000, Copyright © 2026 Virtastic.

This file says what the license of this repository covers and what it does not.

## 1. Covered: Virtastic's own work

The build scripts, programs, modules, patches' own additions, style sheets, tools and documentation written for this project are under the
GNU Affero General Public License, version 3 only (`AGPL-3.0-only`, see [LICENSE](LICENSE)), unless a file or section 3 says otherwise.

## 2. Not covered: Microsoft's material

The branch `windows-2000`, and every ISO and update file made from it, contain material that belongs to Microsoft Corporation:
Windows 2000 logos and artwork, icons, pointers, wallpapers, sounds, animations, help and dialog texts, and fonts or letters taken from
fonts (Tahoma, Arial, Times New Roman, Courier New, Verdana, MS Sans Serif and others). ISOs and update files from release 13 on also contain
the Visual Basic 5/6 and MFC libraries that came with Windows 2000 (`msvbvm50/60.dll`, `mfc40/40u/42/42u.dll`); the repository does not.

- Virtastic does not own it, claims no right in it and **grants no license for it**. The AGPL does not apply to it.
- It is there for one personal image. It may not be published, sold or passed on.
- A public version of this project has to be made without it.

Paneless 2000 is not affiliated with, associated with, authorized, sponsored, endorsed or supported by Microsoft Corporation.
Microsoft, Windows and the other product names are trademarks of the Microsoft group of companies.

## 3. Parts from other projects

These keep their own licenses. Changed versions of them are under the same license as the original.

| Part | Used for | License |
|---|---|---|
| [MENT2K](https://github.com/User738git/MENT2K), from [Chicago95](https://github.com/grassmunk/Chicago95) | base of the GTK theme | GPL-3.0-or-later / MIT; its icons (from SE98) GPL-2.0 |
| [Redmond97](https://github.com/matthewmx86/Redmond97) | window frames | GPL-3.0 |
| marco (MATE) | window manager, patched | GPL-2.0-or-later |
| xfce4-panel, xfdesktop (Xfce) | taskbar and desktop, patched | GPL-2.0-or-later, libraries LGPL-2.1-or-later |
| Wine, and letters from its bitmap fonts | programs for Windows, some rebuilt files | LGPL-2.1-or-later |
| Wine Mono, Wine Gecko | fetched by the build | their own (MIT, LGPL, MPL-2.0 and others) |
| [chromebook-linux-audio](https://github.com/WeirdTreeThing/chromebook-linux-audio), [alsa-ucm-conf-cros](https://github.com/WeirdTreeThing/alsa-ucm-conf-cros), [cros-keyboard-map](https://github.com/WeirdTreeThing/cros-keyboard-map) | Pixelbook sound and keyboard | BSD-3-Clause |
| Style sheets and settings for Firefox and Thunderbird | the programs themselves come unchanged from Mozilla | the programs: MPL-2.0 |
| LibreOffice dialog and text files that we changed | classic layout | MPL-2.0 |

The ISO also contains about 1,800 packages from Ubuntu, Mozilla and others. The license of each is in
`/usr/share/doc/<package>/copyright` on the running system, and Ubuntu offers their source code at
[packages.ubuntu.com](https://packages.ubuntu.com).

Game engines are downloaded by `install-games` from their own projects, under their own licenses. No game data is included.

## 4. No warranty

The software is provided as it is, without warranty of any kind. Installing it can erase a disk. Back up first.
