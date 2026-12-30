# apps2: WordPad, Outlook Express, Pinball, missing Win2K icons

Everything lives in `apps2/`. Changes to other workstreams are unified diffs in `apps2/patches/`
(apply from the project root with `patch -p1 < apps2/patches/<file>`; all four were checked with `--dry-run`).

## 1. Copy the overlay

```
cp -a apps2/rootfs/. "$CHROOT"/          # same as the other workstreams' rootfs/
```

It adds:

| Path | What |
|---|---|
| `/usr/local/bin/paneless-wordpad`, `/usr/lib/paneless-wordpad/w2kwordpad/` | WordPad replica (Python GTK3). Imports `w2k.common` from `/usr/lib/paneless-accessories` (accessories workstream) |
| `/usr/share/paneless-wordpad/` | toolbar, format bar and ruler bitmaps from wordpad.exe, client-edge border |
| `/usr/share/icons/Win2K/{16,22,24,32,48}x*[@2]/apps/` | missing Win2K icons (see section 5) |
| `/usr/share/paneless/oe/` | Outlook Express skin: `install/` (autoconfig, policies), `chrome/` (userChrome.css + art), `start/` (OE start page), `oe-folder-names.sh` |
| `/usr/share/applications/paneless-outlook-express.desktop` | "Outlook Express" (Icon=msimn, mailto: handler) |
| `/usr/local/bin/paneless-outlook-express` | runs `/opt/thunderbird/thunderbird`; snap fallback via `/usr/local/sbin/paneless-oe-snap-chrome` |

## 2. chroot-setup.sh lines

```
# apps2: WordPad bytecode, icons, Outlook Express (Thunderbird tarball, needs network)
python3 -m compileall -q /usr/lib/paneless-wordpad
gtk-update-icon-cache -f -t /usr/share/icons/Win2K
bash /path/to/apps2/outlook-express/setup-outlook-express.sh     # copy the script into the chroot first
```

`setup-outlook-express.sh` downloads the current Thunderbird ESR tarball from archive.mozilla.org and checks
SHA256SUMS + its signature against the Mozilla release key fingerprint, then the tarball checksum. It then:

- unpacks it into `/opt/thunderbird`
- copies the autoconfig into it (`paneless.cfg`, `defaults/pref/paneless-autoconfig.js`, `distribution/policies.json`; updates off)
- generates `/usr/share/paneless/oe/locale/messenger.properties` (the OE folder names)
- links `/usr/local/bin/thunderbird`
- purges Ubuntu's snap-transitional `thunderbird` deb and drops thunderbird from the snap seed, like `setup-firefox.sh` does for Firefox
- sets Outlook Express as the mail program:
  - `x-scheme-handler/mailto` and `message/rfc822` in `/usr/share/applications/mimeapps.list` and `/etc/xdg/mimeapps.list`
  - `MailReader=paneless-outlook-express` in `/etc/xdg/xfce4/helpers.rc`, plus an Xfce helper

Pin a version with `TB_VERSION=153.9.0esr`. Rerun the script to update Thunderbird.

**If Thunderbird has to stay a snap:** the snap cannot read `/opt` autoconfig, so `paneless-outlook-express` runs
`paneless-oe-snap-chrome` before every start. That copies `/usr/share/paneless/oe/chrome` into
`~/snap/thunderbird/common/.thunderbird/<profile>/chrome` and adds the key prefs to `user.js`, which gives you
the skin, the toolbar labels and art. You lose the parts done in JavaScript:
- the OE start page
- the folder bar text
- the Contacts pane
- the window title
- the Local Folders setup
- the OE folder names

Packages: none new for WordPad (python3-gi, gir1.2-gtk-3.0 are already in the image). `libreoffice-core`
(`soffice`) is optional: if it is there, WordPad opens .doc/.docx/.wri/.odt through it.
Outlook Express needs `curl gpg xz-utils unzip` at build time.

## 3. Patches (`apps2/patches/`)

| Patch | Target | Change |
|---|---|---|
| `01-accessories-wordpad-and-icons.patch` | accessories | `paneless-wordpad.desktop`: Exec/TryExec `paneless-wordpad` (was AbiWord), Icon=wordpad, RTF/DOC/DOCX/ODT/WRI MIME types. Sound Recorder, Imaging, Media Player and Character Map desktop files and `ICON` constants use the new icons (`sndrec32`, `kodakimg`, `mplayer2`, `charmap`) |
| `02-logon-browser-iexplore-icon.patch` | logon-browser | firefox.desktop (Internet Explorer) Icon=iexplore |
| `03-startmenu-icons-pinball-oe.patch` | startmenu | role icons get the new names first (`iexplore`, `msimn`, `kodakimg`, `wordpad`, `sndrec32`, `mplayer2`, `pinball`, `charmap`). Pinball role resolves `paneless-game-pinball.desktop` (then the Flathub id, then `pinball.desktop`). Mail role tries `paneless-outlook-express.desktop` first |
| `04-games-pinball.patch` | games | `pinball` row (see section 4). New genre `accessory`, new route `source` (git tag + CMake), Windows-CD import (`cdimport=1`) in `paneless-game` |

The games patch also needs the pre-import icons copied:
`cp -a apps2/games-overlay/icons/. games/icons/` (adds `{32x32,48x48,64x64}/pinball.png`, the PINBALL.EXE icon).

## 4. Pinball

- `games.tsv`: `pinball  Pinball  accessory  source  k4zmu2a/SpaceCadetPinball@Release_2.1.0  {BIN}/run  PINBALL.DAT  PINBALL.EXE  builddeps=libsdl2-dev,libsdl2-mixer-dev;bin=SpaceCadetPinball;cdimport=1;cdfiles=...`
- `sudo paneless-games-install pinball` does the build:
  1. installs `build-essential cmake git pkgconf` + the SDL2 dev packages
  2. shallow-clones the tag and builds with CMake. Ubuntu 26.04 has CMake 4, so it passes `-DCMAKE_POLICY_VERSION_MINIMUM=3.5`
  3. installs the binary into `/opt/paneless-games/pinball/` with `run` and `VERSION`
  4. writes `paneless-game-pinball.desktop` with `X-PANELESS-StartMenu=Programs/Accessories/Games`
- First launch: the Setup dialog offers:
  - **Copy from a Windows 2000 or Windows XP CD...**: finds `I386`, copies plain files and expands `PINBALL.DA_` etc. with cabextract
  - copy from an installed `Program Files\Windows NT\Pinball` folder
  - open the folder yourself

  Files go to `~/Games/Windows Games/Pinball/`. The game runs there (SpaceCadetPinball searches the working directory first).
  After the import, `paneless-game` extracts the icon from the user's PINBALL.EXE, as for every game.
  No Microsoft data is bundled or downloaded.
- Start menu: **Programs > Accessories > Games > Pinball**. `paneless-startmenu` already had the role; patch 03
  points it at the installer's desktop id. The `accessory` genre gets no Programs > Games subfolder.
- Tested: Windows-CD import with a fake CD tree (PINBALL.DAT/MID/SOUND*.WAV copied, game started in the folder),
  installer `--dry-run`. **Not tested:** the actual CMake build. The host has no SDL2_mixer dev files, and the resolute
  packages are `libsdl2-dev 2.32.10` and `libsdl2-mixer-dev 2.8.1` (universe).

## 5. Icon overlay (Win2K theme, `/usr/share/icons/Win2K/<size>/apps/`)

Sizes: 16, 22 (16 padded), 24 (16 padded), 32 and 48, each with an `@2` nearest-neighbour double
(48@2 = 32 x3 when the exe has no 48 frame). Aliases are symlinks.

| Icon names | Source |
|---|---|
| `wordpad`, `paneless-wordpad` | wordpad.exe 128 |
| `wordpad-document`, `paneless-wordpad-document` | wordpad.exe 154 (WordPad window/title icon) |
| `sndrec32`, `paneless-sndrec32` | sndrec32.exe 10 |
| `kodakimg`, `paneless-imaging` | kodakimg.exe 128 |
| `iexplore`, `paneless-iexplore` | iexplore.exe 32528 |
| `msimn`, `paneless-msimn`, `paneless-outlook-express` | msimn.exe 2 |
| `pinball`, `paneless-pinball`, `paneless-game-pinball` | pinball.exe ICON 1 |
| `mplayer2`, `paneless-mplayer2` | mplayer2.exe 110 |
| `charmap`, `paneless-charmap` | charmap.exe 111 |

After copying: `gtk-update-icon-cache -f -t /usr/share/icons/Win2K`. Rebuild with
`tools/build_icons.py <dump> <extra-ico-dir> apps2/rootfs <contact-sheet.png>`. The contact sheet is
`screenshots/icons-contact-sheet.png`.

## 6. WordPad

`paneless-wordpad [file]` opens an untitled "Document - WordPad".

- Window: menus File Edit View Insert Format Help. Toolbar from wordpad.exe bitmap 140 (New Open Save | Print Print Preview |
  Find | Cut Copy Paste Undo | Date/Time). Format bar from bitmap 139 (font, size, script "Western", B I U, colour, align
  L/C/R, bullets). Ruler with the real indent markers. Status bar "For Help, press F1" with menu prompts taken from wordpad.exe.
- Files:
  - .rtf: its own RTF reader/writer covering fonts, sizes, B/I/U/strike, colours, alignment, indents and bullets, `\u`, `\'xx`
  - .txt and Unicode text
  - .doc/.docx/.wri/.odt: opened through `soffice --headless --convert-to rtf` if it is installed. Saving them warns and writes RTF.
- Dialogs: New, Find, Replace, Date and Time, Paragraph, Tabs and Options use Win2K dialog-unit geometry.
  Font is GtkFontChooser. Print and Print Preview use GtkPrintOperation. Also Page Setup, Send (xdg-email), and the colour menu.
- Settings: window size is saved in `~/.config/paneless/wordpad/`. Help > About runs `winver --app` (shared accessories helper).
- Env overrides for testing: `PANELESS_ACC_LIB`, `PANELESS_WORDPAD_LIB`, `PANELESS_WORDPAD_SHARE`.

## 7. Outlook Express (Thunderbird ESR 153)

`paneless.cfg` (autoconfig) does the following:

- Prefs:
  - system title bar, icons-above-text toolbar
  - no account hub on first start, no update/telemetry/donation pages
  - Tahoma UI, Arial 10pt message text
- Copies `userChrome.css` and the art into the profile. It refreshes them when `chrome/paneless-version` changes, and keeps a user's own chrome dir as `chrome.bak`.
- Registers chrome overrides:
  - `messenger.properties` with OE folder names
  - the `chrome://paneless-oe/` package for the start page
- Shows the OE start page where Thunderbird shows Account Central.
- Creates Local Folders with Inbox, Outbox, Sent Items, Deleted Items and Drafts in OE order.
- Sets the toolbar to New Mail | Reply, Reply All, Forward | Print, Delete | Send/Recv | Addresses, Find. The art is the real OE 22x20 cold/hot bitmaps; on the start page only New Mail, Send/Recv, Addresses and Find show, like OE.
- Sets the window title to "Outlook Express" or "Inbox - Outlook Express".
- Adds the dark grey folder bar, the "Folders" pane title, the Contacts pane, and the "Working Online" / "No new messages" status panes.
- Moves the menu bar first, with menus File Edit View Tools Message Help (Go and Events/Tasks hidden), and the Windows flag at its right.
- Hides the Spaces toolbar, the app menu and the search bar. The tab strip appears only when a second tab opens (Settings, Address Book).

Test without root: `WORK=<dir> outlook-express/tools/test_oe.sh <unpacked thunderbird dir> 1024x768 1 out.png`
(`PREPARE_ONLY=1` to only prepare. `PANELESS_ROOT` points the cfg at a fake root and `PANELESS_OE_DEBUG=<file>` logs.)

Maintenance: the CSS targets TB 15x DOM ids (`#unifiedToolbarContent li.<item>`, `#folderTree`,
`#status-bar`). The cfg patches `MailE10SUtils.loadURI` for `accountCentralBrowser`.
Check both after a major Thunderbird upgrade.

## 8. QA (compare images)

- `screenshots/compare-wordpad.png`: ours | real, 600x411 at 1x. The toolbar band is pixel-exact; format bar, ruler and status bar are within 1px. Also `wordpad-2x-rtf.png` (2x, formatted RTF with bullets).
- `screenshots/compare-outlook-express.png`: ours | real (start page, 600x411). Also `outlook-express-1x.png`.
- `screenshots/compare-pinball.png`: ours (Setup dialog in the zenity fallback, because yad is not on the test host; icon 16/32/32@2) | real game. The table itself needs the user's PINBALL.DAT.
- `screenshots/icons-contact-sheet.png`: every overlay icon at every size.

Remaining gaps:

- **OE:**
  - no "Outlook Express" root row above Local Folders (Thunderbird has no such node), and no dotted tree lines
  - Find is disabled on the start page
  - New Mail without a mail account opens nothing: Thunderbird needs an identity, while OE opens the compose window
  - the compose window, the Address Book and messages in the list are only themed by the GTK theme, not restyled as OE's
  - the start page's Identities menu does nothing
  - fonts on the start page are DejaVu/Liberation, not Verdana
- **WordPad:**
  - ruler digits are drawn in Tahoma 8, so they are slightly different
  - the Font dialog is GTK's, not the Win2K ChooseFont
  - no OLE objects: Insert > Object shows the Win2K "Failed to create object" warning
- **Pinball:** the CMake build has not been run here. SpaceCadetPinball's window title is "Pinball", not "3D Pinball for Windows - Space Cadet".
