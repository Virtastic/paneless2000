# Round 20, shell: what to merge

Whole files in `rootfs/<part>/rootfs/...` (same paths as in the tree), text changes also as `patches/<part>.patch` (`patch -p1`, clean on 2026-12-27).
Not in a patch because they are binary: `deskmenu` `libpaneless-deskmenu.so`, `taskbar3` `libpaneless-toolbar.so`, `apps2` icons `paneless-themes.png` (6).
Copy the files; no order among the parts, but each part completely (they call each other, see below). No new Ubuntu package.

## New files
- `shellnet`: `paneless-owner-helper` (755, root) with its own action `org.paneless.owner` (`auth_admin`, no keep). A helper of its own because no existing one may change an owner:
  it takes fixed words, checked user/group numbers and opens the path folder by folder without following links. Attacks: `tests/owner-attack-1.sh`, `-2.sh`.
- `shellnet`: `usr/lib/NetworkManager/dispatcher.d/pre-up.d/50-paneless-sharing` (**755, root, or NetworkManager ignores it**).
- `explorer/nearby.py`, `popups/nearme.py` (Computers Near Me through avahi), `shellfolders/ipswitch.py` (TCP/IP tick), `cpl2/themes.py`, `themefile.py` (Desktop Themes),
  templates `dlg/themes/*`, `dlg/main/DIALOG_TOUCHPAD.txt`, `shell2` `dlg/shell32/DIALOG_1099.txt`, `shell2` `paneless-no-program.desktop` (stands for "no program" after a type was deleted; hidden).

## Changes that belong together
- `explorer/sendto.py` has the new D-Bus method `TypeNames`; the desktop module sorts by Type with it.
- `paneless-exts.h` is the same file in `deskmenu/` and `taskbar3/`, compared with `explorer/exts.py` by `qa/round16/tests/exts.py`; both libraries here are built from it
  (only libc symbols up to GLIBC_2.34; `chroot-setup.sh` builds the desktop one again).
- `shell3` `programs.txt`: one line, `themes`. Control Panel does not list it, as in Windows 2000.
- `shellnet` `paneless-share-helper`: new word `card` with checked card names; writes `/etc/systemd/system/smbd.service.d/50-paneless-cards.conf`. `tray` `connprops.py` calls it.
- `network` `nm_backend.py`: Disable also stores "do not connect by itself", Enable puts it back.
- Colour schemes: `cpl2` `schemes/apply` makes recoloured copies of our style sheets in `~/.local/share/paneless/schemes/<key>/web`, link `web-look`.
  `logon-browser/firefox` `paneless.cfg` and `apps2` `oe/install/paneless.cfg` lay them over the originals when the program starts. Only `.css`, `.svg`, `.png`, never a script.
  `/opt/thunderbird/paneless.cfg` is a copy of the second file: it has to be refreshed too, also by the update. `VERSION` in `apply` went from 10 to 11: old copies are remade at logon.
  A new style sheet of Internet Explorer or Outlook Express needs nothing; a new colour variable should say in its name what it is (`paneless_scheme.variable()`).
- `startmenu` `panel-start-button.css` uses the theme's colour names, `office` `paneless_status.py` asks `paneless_scheme`.
- `sweep/netdrive.py`: question about an unknown SSH server (No is the default), changed key refused with a text of its own.
- `explorer` `paneless-explorer.desktop`: `X-GIO-NoFuse=true`. Without it GIO hands over `/run/user/1000/gvfs/...` instead of the address, also for a connection that is closed.
- `shellnet` `pages.py`: no Sharing page for folders on another computer (`winapps/engine/` has an old copy of this file that is not built).
- `filedlg/paneless-balloon`: balloons hang from the taskbar on every edge.

## Test after merging
1. **Open: `qa/smoke/arguments.py` and `buttons.py` were not run** (VPN Properties, which use the changed `connprops.py`, are only opened there). `every.py` was stopped after 416
   entries: "BAD" only for programs that need an argument and Ubuntu's hidden entries; `paneless-no-program.desktop` is one of them (it ends with 2 without a file). `qa/round16/tests/exts.py`: PASS.
2. Properties > Security > Advanced > Owner on a folder of root: password, owner changed; Cancel: nothing changed. `tests/owner-attack-*.sh` as a normal user: all refused.
3. Tools > Folder Options > File Types: New, Delete, Change, Advanced; Reset nothing by hand, `gio mime` must agree.
4. Start > Run `themes`; Mouse in Control Panel on the Pixelbook: page Touchpad (only there when the X server has one; the real touchpad was never tried).
5. Display > Appearance: Spruce, start Internet Explorer, Outlook Express, Word; then Windows Standard: `~/.local/share/paneless/web-look` is gone and everything is grey again.
6. Local Area Connection: untick File and Printer Sharing, restart, `systemctl show smbd -p RestrictNetworkInterfaces`; Disable, restart: still disabled.
7. Taskbar to the right edge, wait for a balloon; Arrange Icons by Name, log off and on: order kept.

## Not done
See `TABLE.tsv`: Client for Microsoft Networks stays ticked (no real part behind it per card); schemes need a restart of Internet Explorer and Outlook Express, and the
black strokes in Word's and Excel's toolbar pictures cannot be seen in High Contrast Black; GVfs cannot tell an SSH server's fingerprint.
