# wine/: Windows programs open by double-click, like Windows 2000

Wine comes from the Ubuntu archive. `.exe`, `.msi`, `.bat`, `.cmd`, `.com`, `.pif`, `.scr` and `.lnk` files open from
Explorer, the desktop (double-click and deskmenu's Open), Run and cmd. Installers write to C:\Program Files. Their
shortcuts appear in Start > Programs with the program's own icon, and the programs appear in Add/Remove Programs
through `/usr/lib/paneless/arp.d/wine`. No Wine dialog, Wine menu folder or Z:\ path is shown anywhere.

## Round 2 (2026-12-22): first-start box, error boxes, Wine Mono/Gecko, .exe icons

Patches 01-04 are merged. Two new patches, both `patch -p1 --dry-run` clean alone and in sequence against the tree
as of 10:20 (chroot-setup.sh with the new pkginstall block and base-packages list):

| Patch | Changes |
|---|---|
| `patches/05-explorer-exe-icons.patch` | Explorer `views.py` (39 lines): imports `/usr/lib/paneless/wine/exeicons.py` (guarded: Explorer works unchanged if it is missing) and adds `item_icon()`. The two places in `_paint_item` that drew `it.gicon` (Large/Small icons and the Thumbnails fallback) now ask it first. Nothing else in Explorer changes; shellfolders/ and shell3/ edit other parts of views.py |
| `patches/06-chroot-wine-addons.patch` | `chroot-setup.sh`, wine block: comment updated; `chmod 755` also covers `wine-wait`, `peinfo.py`, `exe-icon`, `unpack-addons`; then runs `/usr/lib/paneless/wine/unpack-addons` (prints `!! wine add-ons left as .msi` if it fails; nothing else depends on it) |

New files in `rootfs/usr/lib/paneless/wine/`: `wine-wait`, `peinfo.py`, `exe-icon`, `exeicons.py`, `unpack-addons`.
Changed: `paneless-wine`, `arp.d/wine`. The coordinator's round-1 edits to both scripts are kept.

### What the user sees

- **First start of a Windows program** (no prefix yet, an interrupted one, or after a Wine or add-on update):
  Windows Installer's box appears at once: title = the program's ProductName (or file name), the Installer icon,
  "Please wait while Windows configures <program>", "Gathering required information...", a filling block progress
  bar, Cancel, close box only, hourglass pointer over it. It closes when the program starts. Cancel stops the start
  (setup itself finishes in the background, so the prefix is never left half made). The login-time background run
  never shows it (tested: an update at "login" opened no window). `screenshots/first-start-please-wait.png`,
  `first-start-program-running.png`, `compare-wait-box.png`.
- **Prefix cannot be made** (disk full, broken Wine): "<program>.exe - Application Error" / "The application failed
  to initialize properly (0xc0000142). Click on OK to terminate the application." (`setup-failed-error.png`).
  Never nothing.
- **.NET program while Wine Mono is missing or failed** (fallback only; Mono is in the image): Win2K's loader box
  "<program>.exe - Unable To Locate DLL" / "The dynamic link library mscoree.dll could not be found in the specified
  path <program folder>;.;C:\WINNT\System32;C:\WINNT\system;C:\WINNT;C:\WINNT\system32;C:\WINNT;
  C:\WINNT\System32\Wbem." This is what Windows 2000 itself showed (KB 316091, KB 326019). The suggested
  0xc0000135 text is Windows XP's loader and was not used (refs/SOURCES.md). `dotnet-missing-error.png`,
  `compare-error-box.png`.
- **"Windows cannot find '<name>'..."** for a missing file now uses the same Win2K box. zenity was dropped there:
  it is libadwaita and does not look like Win2K.
- The error boxes use Win2K MessageBox metrics measured against `refs/win2k-message-box-guidebook.png` (text 65 px
  from the frame, first line level with the icon top, centred 75x23 OK, close box only, Esc/Enter/Space close).
  They take the focus and end the desktop's "starting" pointer for the double-click that caused them.
- **Explorer shows each .exe/.scr/.ico file's own icon** (cached in `~/.cache/paneless/exe-icons` by path, size and
  mtime; made by `exe-icon` in the background, one batch at a time, never blocking a redraw; files over 1 GiB and
  .ico over 4 MiB are skipped) (`explorer-exe-icons.png`, `compare-explorer-icons.png`).
  Files with no icon resource (console programs, most .NET test builds) keep the generic program icon, as on Win2K.

### Wine Mono and Gecko (user-approved files placed by the coordinator; nothing downloaded here)

Measured in the VM (QEMU/KVM, 3 GB, live ISO of 07:52 plus this tree's wine/ files):

| Setup | First start (prefix made, program up) | `~/.wine` |
|---|---|---|
| No add-ons (round 1) | 30 s | 1.2 GB |
| Add-ons as .msi, installed into each prefix (silent: wineboot installs Mono, `install_addons` runs `msiexec /qn` for Gecko, which wineboot skips) | 35 s | 1.9 GB (Mono 233 MB, Gecko 104 + 105 MB, Installer cache 185 MB) |
| **Wine's shared install** (what patch 06 builds) | **20-23 s** | **1.2 GB** (only the 28 KB "Wine Mono Windows Support" part per user) |
| Old prefix (made without add-ons) on its next start | box, then silent update: Mono 14 s + Gecko 4 s (per-prefix .msi); 10 s (shared) | |

Per-prefix add-ons cost +700 MB per user (+58 %) and +5 s, so the image uses Wine's shared install:
`unpack-addons` runs once in the chroot, installs the three .msi files headless into a throw-away prefix and moves
the installed trees to `/usr/share/wine/mono/wine-mono-9.4.0` and `/usr/share/wine/gecko/wine-gecko-2.47.4-x86{,_64}`,
where Wine 10 looks first. The trees are Wine's own output from the same files (`diff -r` against the trees that
passed the .NET and Gecko tests: identical). The .msi files are deleted only after their tree is in place; one
that fails stays, and each prefix then installs it silently as before (tested by running it with a 1.5 GB tmpfs:
Mono unpacked, both Gecko .msi kept, rc 1). It needs about 2 GB in `$TMPDIR` (default `/var/tmp`, inside the
chroot) for 26 s. squashfs (xz, -b 1M): the unpacked trees are 128 MiB, the .msi files 183 MiB, so the shared
install also makes the ISO about 55 MiB smaller.

- `mscoree=;mshtml=` is no longer set: `have_addon` finds the shared folders (or .msi files), and the override is
  only added for an add-on that is really absent.
- The prefix stamp is now `wine --version` plus the list of add-ons, so adding, removing or updating one runs the
  silent `wineboot -u` (with the box when it happens on a double-click).
- Tested: a .NET WinForms program (built in the VM with the archive's `mono-mcs`) runs from a desktop double-click
  (`dotnet-program-runs.png`, `.NET Framework 4.0.30319.42000`); a page renders through mshtml/Gecko
  (`gecko-page-in-program.png`); a prefix made while Mono was missing gets it on its next start
  (`old-prefix-addons-please-wait.png`, `old-prefix-addons-dotnet-runs.png`).
- **Add/Remove Programs:** `arp.d/wine` skips every entry published by "The Wine Project" / WineHQ or named
  "Wine Mono ..." / "Wine Gecko ...". With the shared install the prefix holds "Wine Mono Windows Support"; the
  provider prints nothing for it, while an installed program (PANELESS NSIS Test) is still listed.

## Apply order (round 1, merged)

Patches 01-04 were merged by the coordinator; they no longer apply to the tree (expected).

| Patch | Changes |
|---|---|
| `patches/01-build-chroot-wine.patch` | `build.sh`: stages `wine/rootfs` (adds `wine` to the rootfs-only staging loop). `chroot-setup.sh`, just before `log "cleanup"`: installs `wine wine64` with `--no-install-recommends`, plus only those libwine Recommends that are not installed yet, so Mesa and friends are not upgraded and no new libllvm comes in, copies `wine/rootfs/.` to `/`, makes the three scripts executable, runs `update-mime-database`, adds `[Default Applications]` for 9 MIME types pointing to `paneless-wine.desktop` in `/etc/xdg/mimeapps.list`, and runs `update-desktop-database` |
| `patches/02-explorer-wine-program-files.patch` | Explorer `shellns.py`: when the user's Wine prefix exists, C:\Program Files is the prefix's `drive_c/Program Files` (it already holds links to every `/opt/*` program, so nothing that showed there before goes missing). This applies to the Address bar, Folders tree, `from_win` and `file:///Program%20Files`. `explorer.py`: the D-Bus `Execute` method (xfdesktop double-click on a +x file) sends Windows extensions to `paneless-wine open` instead of exec'ing them |
| `patches/03-cmd-run-windows-programs.patch` | `cmdrc`: an unknown command that names a Windows program (`setup`, `hello.exe`, `"C:\Program Files\X\x.exe"`, `foo.bat`, searched in PATHEXT order without regard to case) runs through `paneless-wine cmd`. Batch and console programs run in the same window; GUI programs return to the prompt. `start` hands Windows files to `paneless-wine open` |
| `patches/04-startmenu-run-windows-programs.patch` | Run dialog: a full path to an existing Windows file goes through `paneless-wine open`. Before this, a +x .exe was exec'd directly and failed silently |

## New files (`wine/rootfs/`)

| File | Purpose |
|---|---|
| `usr/lib/paneless/wine/paneless-wine` | Launcher and prefix manager. Subcommands: `open FILE` (double-click/Run), `cmd FILE` (from cmd), `run PROG ARGS` (inside the prefix; used by arp.d argv), `prefix [--background]` (login), `sync`, `env` |
| `usr/lib/paneless/wine/wine-shortcuts.py` | Turns winemenubuilder's output into Win2K shortcuts. Exec becomes `paneless-wine open '<the .lnk>'`, `X-PANELESS-StartMenu=Programs/<folder>` is set, the desktop's `.lnk` twin goes into `~/Desktop/.hidden`, and stale entries are removed after an uninstall |
| `usr/lib/paneless/arp.d/wine` | Add/Remove Programs provider: one JSON line per program, read directly from `system.reg` (no Wine process is started) |
| `usr/share/applications/paneless-wine.desktop` | "Windows Program" handler (NoDisplay) for the Windows MIME types |
| `usr/share/mime/packages/paneless-wine.xml` | Adds `*.com` (as x-msdownload), `*.cmd` (as x-bat) and a new `application/x-ms-pif`; shared-mime-info has no globs for them |
| `etc/xdg/autostart/paneless-wine-prefix.desktop` | `paneless-wine prefix --background` at login |

## Design

- **Packages.** `wine`, `wine64`, `libwine` and `wine-common` come from resolute main/universe (Wine
  10.0~repack-12ubuntu1). The amd64 `libwine` already carries the i386-windows PE DLLs, so **32-bit Windows programs
  run through WoW64 with no i386 multiarch**. This was checked with a 32-bit mingw exe and a 32-bit NSIS installer.
  wineserver is not on PATH in Ubuntu, so the launcher finds it under `/usr/lib/x86_64-linux-gnu/wine/`.
- **Mono/Gecko.** Neither is in the Ubuntu archive. The user approved Wine Mono 9.4.0 and Gecko 2.47.4 (the versions
  Wine 10.0 asks for, from dl.winehq.org, sums in `ADDONS.sha256`); see "Round 2" above. If one is ever absent, the
  launcher sets `mscoree=` or `mshtml=` for it, so the "Wine Mono/Gecko Installer" download dialog never appears.
- **Prefix.** Each user gets `WINEPREFIX=~/.wine` with `WINEARCH=win64`, created by `wineboot -i` with DISPLAY unset.
  No windows can appear and winemenubuilder is off while it runs. Creation takes 30-100 s and the prefix uses about
  1.2 GB per user. Then:
  - `HKCU\Software\Wine\FileOpenAssociations` is disabled, so Wine does not create its own MIME entries.
  - The 32-bit Program Files is set to `C:\Program Files`, and `Program Files (x86)` becomes a link to it. Win2K had
    one Program Files.
  - RegisteredOwner is the user's full name. RegisteredOrganization is empty.
  - Policy `NoDrives` hides Z: (the whole Linux file system) from Windows Open/Save dialogs. The Z:\ path still works.
  - `drive_c/Documents and Settings` links to `/home`. Programs are started with that cwd, so they see
    `C:\Documents and Settings\<user>\Desktop\setup.exe`, not `Z:\home\...`.
  - `drive_c/.windows-label` is "Local Disk".
  - `/opt/*` is mirrored into Program Files as links.
  - `/usr/lib/paneless/wine/apply-look` (winelook/) runs right after creation and again at every login. It has its own
    stamp. This workstream sets no colours or fonts.
- **Silent updates.** `~/.wine/.paneless-wine-version` stores `wine --version`. After an apt update to Wine, the next
  launch runs `wineboot -u` headless. The "Wine configuration is being updated" window never shows. This was tested by
  forcing the stamp to 9.0: the program opened after a silent update.
- **When the prefix is made.** The autostart job builds it 45 s after login, at nice 19 and ionice idle. It is skipped
  in the live session (`/cdrom/casper`) when no prefix exists yet. A double-click when no prefix exists builds it
  first, with the "Please wait while Windows configures" box (round 2).
- **Launch rules** (`open`):
  - `.msi`: `msiexec /i`.
  - `.bat`/`.cmd`: `wine cmd /c` in a paneless-console window titled `C:\WINNT\System32\cmd.exe`.
  - `.lnk`/`.url`: `start /unix`.
  - `.exe`/`.com`/`.pif`/`.scr`: the PE subsystem is read. Console programs get a console window titled with their
    Windows path; GUI programs start directly.
- **Shortcuts.** Wine 10's winemenubuilder writes `.desktop` files whose Exec points at the target exe. After every
  run (once winemenubuilder is done, and again when wineserver exits), `wine-shortcuts.py`:
  - finds the real `.lnk` in the prefix's Start Menu or Desktop folders and points Exec at it, so arguments and the
    working folder are kept;
  - tags `X-PANELESS-StartMenu=Programs/<folder>`, which places the entry in the Win2K Start menu at `Programs\<folder>`,
    not under "Wine". The menu is rebuilt over D-Bus (`org.paneless.StartMenu` `rebuild`);
  - hides the desktop `.lnk` twin with `.hidden`. GLib caches `.hidden` for 5 s, so a detached child re-announces the
    file 6 s later; without that, a new `.lnk` stayed visible;
  - removes entries whose `.lnk` is gone (uninstalled), including their menu files and empty folders.
  Wine's own `wine-extension-*`/`wine-protocol-*` entries are always deleted.
- **arp.d/wine.** It reads the `Uninstall` keys (native and Wow6432Node). Fields:
  - `size_bytes`: `EstimatedSize`; otherwise `du` of `InstallLocation`, the uninstaller's folder or a
    `Program Files\<name>` guess (what Win2K did).
  - `icon`: `DisplayIcon` is extracted from the PE's RT_GROUP_ICON into `~/.cache/paneless/arp-wine-icons/*.png`. For
    MSI it falls back to `C:\windows\Installer\{GUID}`, then winemenubuilder's icon, then `application-x-executable`.
  - `install_date`: `InstallDate`; otherwise the time the key was written.
  - `uninstall`: `[paneless-wine, run, uninstaller, --remove, <key>]`, which runs exactly what Win2K's Remove button ran.
  - `change`: `msiexec /i <GUID>` for MSI unless `NoModify` is set, `ModifyPath` if present, otherwise `null`.
  SystemComponent and ParentKeyName entries are skipped, as Win2K's list did.

## ISO size

- Download: 208 MB of debs (wine, wine64, libwine, wine-common, libxkbregistry0, libcapi20-3t64, libz-mingw-w64).
  Installed: 1218 MB. The other Recommends listed in patch 01 are already in the base image except libodbc2
  (small).
- **Measured squashfs (xz, `-b 1M`, as build.sh): 300,797,952 bytes, about 287 MiB more on the ISO.** No i386
  multiarch is needed. Adding it with `wine32` would cost roughly another 250 MB and is not required.
- Per user on disk: about 1.2 GB for the prefix, created on first use or 45 s after login on an installed system.
- Round 2: Wine Mono + Gecko as shared install add 128 MiB of squashfs (the .msi files alone would add 183 MiB).

## Test evidence, round 2

Tested in the VM (desktop double-clicks, real windows): the Please-wait box on a new prefix and on an outdated one,
program start after it, .NET program, Gecko page, old prefix getting Mono, the Mono-missing box, the setup-failure
box, Explorer icons, no box for the login-time update, ARP hiding (and a real program still listed),
`unpack-addons` as root (success, and the disk-full path), shortcut sync hiding a new `.lnk`.
Tested only in a harness (not inside the chroot build): `unpack-addons` ran as root in the live VM with
`ADDONS_DIR`/`TMPDIR` pointing at a scratch disk, not in `chroot-setup.sh`; `exe-icon` and the icon cache were checked
on the host and through Explorer, but huge files (the 1 GiB limit) only by reading the code path.
Not tested: a full `build.sh` run with patch 06; the Cancel button during a real first setup (by code: the box
writes the cancel file, setup finishes, the program is not started); 2x (HiDPI) rendering of the new boxes and
Explorer's 64 px icon size; `.scr` icons (same code path as `.exe`); a real .NET or Gecko-using commercial program.

## Test evidence, round 1 (QEMU/KVM, live ISO, Wine from the archive; `screenshots/`)

The test programs were built in the VM from archive tools only: mingw-w64 (hello.exe GUI, con.exe console, both 32-
and 64-bit), NSIS (`nsistest-setup.exe`) and wixl (`msitest.msi`). Nothing was downloaded from third parties.

| Check | Result | Shot |
|---|---|---|
| Desktop double-click of the NSIS installer from a fresh account: prefix built silently, Win2K-looking installer, default `C:\Program Files\PANELESS NSIS Test` | pass | `nsis1.png`, `nsis3.png` |
| Desktop shortcut uses the program's icon; the `.lnk` twin is hidden (also tested from a clean state after the 5 s cache fix) | pass | `hid1.png`, `hidden-lnk-after-install.png` |
| Start > Programs > PANELESS NSIS Test > NSIS Hello / Uninstall, with the right icons; launching it from there | pass | `sm3.png`, `launch1.png` |
| MSI double-click: installs to C:\Program Files\PANELESS MSI Test, Start > Programs entry | pass (the test MSI has no UI tables, so it installs silently) | `msi-sm.png`, `compare-startmenu.png` |
| Explorer C:\Program Files shows the Wine installs; the Address bar shows `C:\Program Files\PANELESS NSIS Test` | pass | `exp1.png`, `exp2.png`, `compare-program-files.png` |
| +x `hello.exe` on the desktop (Execute path) sees `C:\Documents and Settings\xubuntu\Desktop\hello.exe` | pass | `exe2.png`, `upd2.png` |
| `.bat` double-click opens a console: `%ProgramFiles%`=C:\Program Files, cwd = C:\Documents and Settings\... | pass | `bat2.png` |
| cmd: `con one two`, `hi` (bat), `dir /b *.exe`, `"C:\Program Files\...\hello.exe"`; GUI returns the prompt | pass | `cmd1.png` |
| Run: `"C:\Program Files\PANELESS MSI Test\msihello.exe"` | pass (needs patch 04) | `run3.png` |
| arp.d/wine output for both programs (size, PNG icon, date, uninstall/change argv) | pass | `arp-wine-output.txt` |
| Uninstall through the provider's argv: NSIS shows its confirmation, MSI runs silently; files, shortcuts, menu entries and the ARP entry are gone | pass | `un1.png`, `un3.png` |
| Simulated Wine upgrade: silent `wineboot -u`, then the program opens | pass | `upd2.png` |
| Windows Open dialog: no Z: drive | pass | `wine-dialog-no-z-drive.png` |
| 2x: winelook `apply-look` at scale 2 gives a crisp double-size NSIS installer | pass | `nsis-2x.png` |
| deskmenu Open: calls Explorer `Launch`, which opens the default app for the type (`paneless-wine.desktop`). This is the same path as double-clicking a non-+x installer, which passed. The VM's ISO predates deskmenu, so the deskmenu menu itself was not clicked | passes by code path | |

Real Win2K references are in `refs/` (GUIdebook); the side-by-side images are `screenshots/compare-*.png`. No real
Win2K screenshot of a C:\Program Files listing was found online; see `refs/SOURCES.md`.

## Not done / known gaps

- **.exe icons on the desktop** are still the generic program icon (Explorer has them, patch 05). xfdesktop 4.20
  only asks for file thumbnails when `show-thumbnails` is true, and theme-fixes sets it false
  (`xfce4-desktop.xml`, line 570; Win2K desktops showed no picture previews). Turning it on would also preview
  every image on the desktop. If theme-fixes agrees to that, the same `exe-icon` helper can be wrapped as a tumbler
  `.thumbnailer` for `application/x-msdownload`; not done here because it changes another workstream's setting.
- The "Please wait" box's wording and layout follow Windows Installer, but no real screenshot of that exact box was
  found; `compare-wait-box.png` uses Win2K Setup's progress page (same icon, bar and wording style).
- A program that runs Wine's own `iexplore.exe` gets a window titled "Wine Internet Explorer" (ieframe's string;
  `gecko-page-in-program.png`). Programs that embed mshtml show their own title; web links from programs go to the
  Linux browser through winebrowser. Changing that title needs an ieframe resource change (winelook/).
- Wine Mono's WinForms paints a beige window background (`dotnet-program-runs.png`), not Win2K grey: a Mono theme
  matter for winelook/ (`HKCU\Control Panel\Colors` is not read by Mono's own theme).
- Found while testing (not wine/'s): Explorer shows the generic icon for the desktop's "Windows 2000 Setup" launcher
  (xfdesktop shows the Setup icon; `explorer-exe-icons.png`). Desktop shortcuts made by installers show no shortcut
  arrow on xfdesktop (Explorer draws it).
- Wine 10 run **as root** aborts at once ("free(): invalid pointer") when `TMPDIR` is set; `unpack-addons` unsets it
  (the chroot runs with `env -i` anyway). Users' sessions are not affected (tested).
- `ver` inside Wine's cmd reports Windows 10. Wine's default Windows version is kept because modern installers refuse
  Win2K. `PANELESS_WINE_WINVER=win2k` sets it per user. PANELESS's own cmd banner is unaffected.
- Wine windows without a saved position open at the top-left corner (CW_USEDEFAULT under marco). Win2K cascades
  them. This is a marco or winelook matter.
- The profile is `C:\users\<user>` inside Wine (Wine 10 hard-codes it). Desktop, My Documents and Start Menu already
  point to the PANELESS folders, and launched programs see `C:\Documents and Settings\...` paths.
- "thunderbird" (from /opt) is listed in C:\Program Files. It was already shown there before, when C:\Program Files
  was /opt.
- MSI progress/UI dialogs were not seen because the wixl test package has no UI tables. NSIS progress dialogs were
  seen.
- **Finding for games/:** `paneless-game` calls `wineserver -w`, which is not on PATH on Ubuntu. Use
  `/usr/lib/x86_64-linux-gnu/wine/wineserver`, or the `WINESERVER` that `paneless-wine env` exports.
- Add/Remove Programs display is cpl2/pkginstall's job. This workstream supplies only the provider and did not edit
  cpl2.

## Visual Basic and MFC libraries (release 13; user, 2026-12-25: "Add them")

Windows 2000 came with msvbvm50.dll, msvbvm60.dll, mfc40(u).dll and mfc42(u).dll; Wine has none of them. They come from the owner's own CD:
`wine/tools/get-runtimes.sh CD.iso` puts them in `rootfs/usr/lib/paneless/wine/w2k` (sums in `RUNTIMES.sha256`; never in the repository).
`apply-look` (`runtimes()`) copies them into each user's `C:\windows\syswow64` when they are missing there, never over a file a Setup brought, and
registers them. Real copies, no links: an old Setup must be able to replace them. The .ocx controls (comctl32.ocx, comdlg32.ocx ...) were
not part of Windows 2000: a program's own Setup brings them.
Test: `winapps/tests/runtimes` (a minimal Visual Basic 6 program) and the CD's own WordPad and Paint.
