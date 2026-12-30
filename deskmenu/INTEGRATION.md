# deskmenu: Windows 2000 desktop right-click menus

Right-clicking a desktop icon or the empty desktop showed xfdesktop's Linux menu (Create Launcher..., Open Terminal Here,
Create Archive...). This folder replaces it with the Win2K menus, inside xfdesktop only.

## How
`libpaneless-deskmenu.so` is a GTK3 module added to `GTK3_MODULES` by `/etc/X11/Xsession.d/66paneless-deskmenu`.
- It returns at once unless the program is `xfdesktop`. `PANELESS_REAL_DESKMENU=1` turns it off.
- An emission hook on `GtkWidget::show` catches the menu xfdesktop is about to pop up (it carries `--xfdesktop-icon-list`).
  The hook empties the menu and refills it with the Win2K items.
- It uses xfdesktop's exported functions (via dlsym) for icon positions, the clipboard and reload.
- It identifies the special icons by their launcher's `Exec=` (`paneless-explorer mycomputer|mydocs|network|recycle`, IE's
  `exo-open --launch WebBrowser`), so renaming them keeps the right menu.
- Bold default item, Win2K separators, and a Win2K 7x7 tick for check items (PNG, 1x and 2x).
- Debug output: `PANELESS_DESKMENU_DEBUG=1`.

| Icon | Menu |
|---|---|
| My Computer | **Open**, Explore, Search..., Manage / Map Network Drive..., Disconnect Network Drive... / Create Shortcut, Rename / Properties |
| My Documents | **Open**, Explore, Search... / Send To > / Copy / Create Shortcut, Delete, Rename / Properties |
| My Network Places | **Open**, Explore, Find Computer... / Map Network Drive..., Disconnect Network Drive... / Create Shortcut, Rename / Properties |
| Recycle Bin | **Open**, Explore / Empty Recycle Bin (greyed when empty) / Create Shortcut / Properties |
| Internet Explorer | **Open Home Page** / Create Shortcut, Delete, Rename / Properties |
| Folder | **Open**, Explore, Search... / Send To > / Cut, Copy, Paste / Create Shortcut, Delete, Rename / Properties |
| File, shortcut, several selected | **Open**, Open With... (files) / Send To > / Cut, Copy / Create Shortcut, Delete, Rename (not with several selected) / Properties |
| Desktop | Active Desktop > / Arrange Icons >, Line Up Icons, Refresh / Paste, Paste Shortcut / New > / Properties |

Actions:
- Open, Explore and Find Computer go to paneless-explorer. Search... runs paneless-search. Manage runs compmgmt.
- Properties:
  - Desktop: Display Properties.
  - My Computer: System Properties.
  - My Network Places: Network and Dial-up Connections.
  - IE: Internet Options.
  - Files and My Documents: Explorer's Properties sheet.
  - Recycle Bin: new Recycle Bin Properties dialog.
- Delete and Empty Recycle Bin go through Explorer's Win2K confirmations. Cut, Copy and Paste use xfdesktop's clipboard. Paste Shortcut and Create Shortcut make "Shortcut to X" or links.
- Rename is an inline Win2K edit box under the icon. Win2K's invalid-character message appears when it is needed. Launcher `Name=` is rewritten and the launcher re-trusted.
- Arrange Icons by Name, Type, Size or Date puts the special icons first, then folders, then the rest by the chosen key. Auto Arrange re-arranges after changes. Both settings are kept in `~/.config/paneless/deskmenu.ini`.
- New > offers Folder, Shortcut (Create Shortcut wizard), Briefcase, Bitmap Image, WordPad Document, Text Document and Wave Sound. The new item lands where you clicked and opens in rename mode.
- Active Desktop:
  - Customize My Desktop and New Desktop Item open Display Properties > Web.
  - Show Web Content shows "Active Desktop is not available on this computer."
  - Show Desktop Icons toggles xfdesktop icons.
- `deskmenu-helper` (Python/GTK3) provides Map Network Drive (GVfs mount, remembered in `~/.config/paneless/mapped-drives.json`), Disconnect Network Drives, the Create Shortcut wizard and Recycle Bin Properties. These dialogs have a Close button only, like `dlgbuttons/`.

## Files
- `rootfs/etc/X11/Xsession.d/66paneless-deskmenu`
- `rootfs/usr/local/lib/paneless/deskmenu/`: `paneless-deskmenu-module.c`, prebuilt `libpaneless-deskmenu.so`, `deskmenu-helper`, `menucheck*.png`
- `patches/`: `01-chroot-setup-deskmenu.patch`, `02-build-stage-deskmenu.patch` (both `patch -p1 --dry-run` clean, not applied)
- `refs/` (see `refs/SOURCES.md`), `screenshots/compare-*.png`, `tools/` (Xvfb harness, not for the image)

## Merge steps (from the project root)
```
for p in deskmenu/patches/*.patch; do patch -p1 < "$p"; done
```
- `chroot-setup.sh`: before the `filedlg:` block, copies `deskmenu/rootfs/.` to `/`, makes the helper executable, and rebuilds the .so with gcc
  (`-ldl`). The shipped .so is kept if gcc or the GTK3 headers are missing.
- `build.sh`: stages `deskmenu/` next to `combos/` (without screenshots/tools/refs/patches).
No changes to session-setup: the Xsession.d snippet is enough, because xfdesktop inherits `GTK3_MODULES`.

## Tested (Xvfb, real xfdesktop 4.20.1 from the 26.04 rootfs, 1x)
Passed:
- All 8 menus render as above (`screenshots/compare-*.png`, `ours-*.png`).
- My Computer: Open, Explore, Search, Manage, Properties, Map Network Drive, Disconnect, Create Shortcut, Rename.
- My Documents: Explore, Properties.
- Network: Find Computer, Properties.
- Recycle Bin: Open, Properties, Empty Recycle Bin (confirmation shown).
- File Delete (confirmation shown, then the file moves to the Recycle Bin).
- Desktop: Properties, Active Desktop Customize and Show Web Content, New Folder (+ inline rename), New Shortcut wizard
  (created a working link), Arrange Icons by Name, Copy + Paste of a folder ("Copy of Projects").

## Round 2 (after merge): fixes and full action test
No new patches: every change is inside `deskmenu/rootfs/`, which the merged `chroot-setup.sh` already copies (and rebuilds
the .so from). The prebuilt `libpaneless-deskmenu.so` was rebuilt from the new source.

Fixes:
- **Auto Arrange did nothing.** It hooked the model at realize, before xfdesktop sets it, and lost the icon view.
  - It now re-hooks on `notify::model` and finds the current view from the toplevels.
  - A dragged icon snaps back into order, like Win2K (`icon-moved`).
- **Show Desktop Icons off left a dead desktop.** With icons hidden, xfdesktop popped up no menu at all, so the icons could never come back.
  - The module now pops up the Win2K desktop menu itself (on the desktop's `event` signal, which runs before xfdesktop's handler).
  - "Show Desktop Icons" now shows the real state.
- **Rename:**
  - Accepting the default name of a new item (or any unchanged name) gave a bogus "Error Renaming File or Folder" box. Fixed: an unchanged name is a no-op.
  - Errors now use Win2K wording ("A file with the name you specified already exists...", "Access is denied...").
- Message boxes have a Close button only.
- Properties with several files selected opens one combined sheet ("Projects, ... Properties") through
  `org.freedesktop.FileManager1.ShowItemProperties`, instead of the first file's sheet.
- **Map Network Drive with an unreachable server** opened GVfs's password prompt. It now probes SMB ports 445/139 first (5 s) and shows Win2K's
  "The mapped network drive could not be created because the following error has occurred: The network path was not found.".
  Cancelling a password prompt goes back to the wizard.

Harness changes (tools/, not staged):
- xfdesktop now runs with the image's whole module stack (about, msgbox, filedlg, combos, deskmenu).
- Browser and mail launches are logged.
- `run.sh stop` kills only its own bwrap tree, by PID. bwrap uses `--die-with-parent`.
- New scripts: `shootscale.sh` (menus at any GDK_SCALE), `dbl.sh` (double-click), `acttest.sh`.

Results (1x unless noted; evidence in `screenshots/actions/`, `screenshots/compare-2x-*.png`):
| Action | Result |
|---|---|
| Scale 2: menu look, bold default, tick, submenu arrows, popup position | PASS (matches 1x doubled: compare-2x-*) |
| Arrange by Name / Type / Size / Date | PASS (specials, folders, then key; date newest first) |
| Auto Arrange (new files, dragged icon snaps back, Line Up greyed) | FAIL, fixed, PASS |
| Send To Desktop / Mail Recipient / My Documents | PASS (link; `xdg-email --attach`; copy) |
| Open With... | PASS (shell2 Open With dialog) |
| Paste Shortcut | PASS ("Shortcut to Projects") |
| Refresh | PASS (model reloaded, outside changes shown) |
| Show Desktop Icons off and back on | FAIL (no menu with icons hidden), fixed, PASS |
| New > Briefcase, Bitmap Image, WordPad Document, Text Document, Wave Sound | PASS (valid BMP/RTF/WAV, empty txt, folder; inline rename) |
| Accept the default name of a new item | FAIL (bogus error box), fixed, PASS |
| IE Open Home Page / double-click IE | PASS (`exo-open --launch WebBrowser`; the harness has no runnable browser) |
| IE Properties | PASS (runs Control Panel's inetcpl.desktop: Internet Options) |
| Rename file: spaces, &, %, single quotes, leading dash | PASS. Leading/trailing spaces are trimmed |
| Rename with `" : ...` | PASS (Win2K "Rename" box) |
| Rename in a read-only folder | PASS (Win2K "Access is denied" text, after fix) |
| Map Network Drive: empty path / unreachable server | PASS / FAIL (password prompt), fixed, PASS |
| Double-click My Documents, My Computer, Network, Recycle Bin, IE, folder, readme.txt | PASS (readme.txt tested in round 1 only, to save RAM) |
| Several files selected: menu (no Rename), Delete, Properties | PASS / PASS ("Confirm Multiple File Delete") / fixed, PASS |
| Read-only file: menu, Delete | PASS (same menu as Win2K; Explorer's normal recycle confirmation) |
| With icons hidden: New Folder/Text, Arrange, Refresh, Properties | PASS (no crash; items appear when icons return) |

## Round 3: hidden extensions, icons of empty files, Win2K in-place rename (patch 03)

Delivered as `patches/03-deskmenu-names.patch` (text) plus `patches/03-libpaneless-deskmenu.so` (the rebuilt prebuilt
module; a text patch cannot carry it). Apply from the project root:

    patch -p1 < deskmenu/patches/03-deskmenu-names.patch
    install -m755 deskmenu/patches/03-libpaneless-deskmenu.so deskmenu/rootfs/usr/local/lib/paneless/deskmenu/libpaneless-deskmenu.so
    sha256sum deskmenu/rootfs/usr/local/lib/paneless/deskmenu/libpaneless-deskmenu.so   # must match patches/03-libpaneless-deskmenu.so.sha256

No change to chroot-setup.sh or build.sh: both already copy deskmenu/rootfs (and rebuild the .so when gtk+-3.0 headers
are there). Screenshots: `patches/03-screenshots/compare-names-*.png`.

What changed (all inside xfdesktop; file names on disk and what GIO reports stay as they are):
- **Labels hide known extensions**, the same rule as Explorer's model.py: a plain file (not a folder, not a .desktop
  launcher), a dot inside the name, a known content type, a non-empty base and an extension of at most 8 characters.
  "readme.txt" shows "readme", "archive.tar.gz" shows "archive.tar", "report.txt.exe" shows "report.txt" with the
  program icon kept, "file." and "noext" are left alone. Done by wrapping XfdesktopRegularFileIcon's peek_label
  (class size checked against the xfdesktop 4.20 layout first; on a mismatch it logs and leaves names alone).
- **Folder Options is followed live**: the same files and key Explorer reads (/etc/paneless/folder-options.ini, then
  ~/.config/paneless/folder-options.ini, any section, `hide_extensions`, default true). Both are watched; a change
  relabels every icon within about 200 ms (up to about 4 s if ~/.config/paneless did not exist yet: GLib polls for it).
- **Empty files get the icon of their extension**: for a zero-size regular file typed application/x-zerosize, the
  type is guessed from the name and its icon used (Notepad icon for "New Text Document.txt", Paint for .bmp, sound
  for .wav). Emblems (read-only, link) are still added by xfdesktop. Arrange by Type uses the same by-name type.
- **Sorting uses the name as shown** (Explorer's sortname); equal shown names ("empty" = empty.bmp / empty.wav) are
  ordered by the full file name. Auto Arrange re-sorts when the option changes.
- **In-place rename edits the name without the hidden extension and keeps it**, as Win2K and Explorer do: typing
  "notes" gives notes.txt, "memo.txt" stays memo.txt, "Memo.TXT" stays Memo.TXT, "a.b" gives a.b.txt. Unchanged
  names are not renamed. The edit box is now Win2K's multi-line edit: centred text that wraps inside the icon slot
  and grows downwards while typing (was a one-line entry that scrolled). It never gets smaller than at the start, so
  the old label underneath stays covered. A rename error names the file as shown ("Cannot rename readme: ...").
- **Clicking elsewhere commits the rename**, like Win2K. Before, a click on the desktop went to xfdesktop and the
  edit box stayed open (found while testing this round).
- **F2 renames in place** (a single selected icon), like Win2K; xfdesktop's own F2 opened its separate rename dialog.
  With several icons selected F2 still goes to xfdesktop.

Tested (Xvfb, real xfdesktop 4.20.1, full GTK3 module stack about:msgbox:filedlg:combos:deskmenu, 1x and
GDK_SCALE=2 at 2048x1536):

| Check | Result |
|---|---|
| Labels with hidden extensions, 1x and 2x (`compare-names-labels-1x-2x.png`) | PASS, 2x matches 1x doubled |
| Same labels as Explorer for the same folder (`compare-names-desktop-vs-explorer.png`) | PASS |
| report.txt.exe: label "report.txt", program icon | PASS |
| Empty .txt / .bmp / .wav / .jpeg icons (`compare-names-before-after.png`) | PASS (were blank) |
| Toggle hide_extensions off/on in ~/.config/paneless/folder-options.ini (atomic replace, like shell2) | PASS, live (off and on at 1x, off at 2x) |
| New > Text Document: box shows "New Text Document", file is "New Text Document.txt" | PASS |
| Rename typing "notes" / "memo.txt" / "a.b" / "Memo.TXT" | PASS: notes.txt / memo.txt / a.b.txt / Memo.TXT |
| Rename report.txt.exe to "summary" (F2) | PASS: summary.exe |
| Long name wraps in the edit box (`compare-names-rename-typed-1x-2x.png`) | PASS, 1x and 2x |
| F2 on My Computer, Escape | PASS: shows "My Computer", nothing renamed |
| New > Folder, type "Stuff", click on the desktop | fixed, PASS: renamed to Stuff |
| F2 + Enter without a change; invalid character; existing name ("notes" next to notes.txt) | PASS: nothing renamed / Win2K message / "Cannot rename readme: A file with the name you specified already exists..." |
| Extensions shown: F2 edits "readme.txt" whole, error names "readme.txt" | PASS |
| Arrange by Name / Type / Size with hidden extensions and empty files | PASS |
| Auto Arrange after rename and after toggling the option (`compare-names-autoarrange-1x-2x.png`) | PASS |
| xfdesktop log | no CRITICAL; only the theme's existing CSS parse warnings |

Seen, not fixed (not caused by this patch): xfdesktop 4.20's label renderer clips the second line of some labels
whose one-line width is just over the wrap width, for example "Empty Text.txt" with extensions shown (it measures one
line, then wraps when drawing). "Empty Text" (extensions hidden, the default) is not affected. Explorer shows the
generic icon for empty files (its model could use the same by-name rule).

## Not tested / known gaps
- Not exercised: a real SMB mount in Map Network Drive (no server in the harness), on real hardware at 2400x1600.
- Outside deskmenu, seen while testing:
  - Deleting a read-only file shows Explorer's normal confirmation, not Win2K's "...is a read-only file..." text
    (belongs to shellfolders/).
  - (Fixed in round 3: blank icon on an empty "New Text Document.txt", extensions shown on desktop labels.)
- Line Up Icons does nothing visible: xfdesktop always keeps icons on the grid already.
- Lock Desktop Items and Synchronize are greyed (no equivalent). Undo is never shown. Briefcase is a plain folder.
- Labels I could not confirm from the CD: IE "Open Home Page"; My Network Places "Find Computer..." (from HIVECLS, might
  be "Search for Computers..." in SP4).
- English only: menus are hard-coded Win2K English labels, matching the rest of PANELESS.
