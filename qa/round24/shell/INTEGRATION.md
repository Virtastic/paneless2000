# Round 24, part `shell`

`python3 -I qa/tools/merge-part.py qa/round24/shell` (dry run of 2026-12-28 against the project of that hour): no conflict, 15 shared files changed, 251 new.
Packages: `packages.txt` (mdbtools, python3-numpy). No service, no new right without a password, nothing switched on.

## Files
| Function | Part | Files |
|---|---|---|
| Active Desktop | `cpl2/` | `paneless_webdesk.py` (settings, one place), `usr/local/bin/paneless-webdesk`, `usr/lib/paneless/webdesk/webshot.py` (draws a page: headless Firefox in bubblewrap), `webitems.py`, `display.py`, templates `dlg/shell32/DIALOG_29954`, `dlg/webcheck/` |
| | `deskmenu/` | `paneless-webdesk.h` (draws and moves the items inside xfdesktop), module `.c` and `.so` |
| | `shell2/` | `folderoptions.py` (two option buttons) |
| Names of icons with large fonts | `deskmenu/` | same module: `names_measure()` |
| Security: Deny | `shellnet/` | `aclmodel.py` (what a set of ACL entries means, both ways), `security.py`, `aclui.py` |
| ICS Settings | `shellnet/` | `icsset.py`, `ics.py`, `dlg/rasdlg/`, `usr/local/libexec/paneless-ics-helper`, `org.paneless.ics.policy` (auth_admin, no keep), dispatcher `90-paneless-ics`, list `/etc/paneless/ics.json` |
| Toolbar Customize | `cpl2/`, `explorer/`, `oesweep/` | `tbcustomize.py` (the box); `tbcust.py`, `chrome.py`, `explorer.py`, `res/tb`, `res/tb20`; `iebar.sys.mjs`, `ie5.sys.mjs`, `skin/iebar.css`, `skin/ieb/` |
| Unlock by an administrator | `security/` | `adminlogoff.py`, `lockscreen.py`, `paneless-greeter-lockaware.py` |
| IExpress | `cpl2/`, `shell3/` | `iexpress.py` (wizard), `usr/lib/paneless/iexpress/package.py` and `stub.exe` (our own program), `dlg/iexpress/`, line in `programs.txt` |
| .msg, .mdb, .accdb, .xcf | `linuxapps/` | `usr/local/bin/paneless-foreign`, `usr/lib/paneless/foreign/` (readers, in bubblewrap without network and home folder), three hidden `.desktop` files, `paneless-foreign.xml`, three lines in `xfce-mimeapps.list` |

## After merging
1. `oesweep/` exists twice: copy the changed and new files of `usr/share/paneless/ie5` to `rootfs/usr/share/paneless/ie5` too, or build.sh stops.
2. If another part changes `paneless-deskmenu-module.c`, rebuild: `gcc -shared -fPIC -O2 -Wall $(pkg-config --cflags gtk+-3.0) -o libpaneless-deskmenu.so paneless-deskmenu-module.c $(pkg-config --libs gtk+-3.0) -ldl`.
3. `90-paneless-ics` and `paneless-ics-helper` must be root's, 755 (NetworkManager ignores a dispatcher script otherwise).
4. Build and update both run `update-mime-database /usr/share/mime` and `update-desktop-database`.
5. Source of `stub.exe`: move `iexpress-stub/` to `cpl2/src/iexpress/` (`build.sh`, needs mingw; not part of the image).
6. Taking an update off (not done here, not tried): in `update/target/engine.py` `undo_run` add `'ics'` to `for h in ('efs', 'quota', 'ras')`; `paneless-ics-helper off` removes rules and list. Denied rights are ordinary ACLs and stay in force without our files.

## Test after merging
- `every.py`, `arguments.py`, `buttons.py`; new names: `iexpress`, `paneless-cpl2 desk Web`.
- Display > Web: tick, New, a page, OK; move it; lock and unlock; log off and on; untick: `pgrep -f webshot` finds nothing.
- File > Properties > Security: deny Read for a second user, read the file as that user, take it back: `getfacl` as before.
- View > Toolbars > Customize in Explorer and Internet Explorer: add Cut, close, open again; Reset.
- LAN Properties > Sharing > Settings with sharing on: tick a service, password, connect from outside, restart the machine.
- Lock as a user, unlock as an administrator: question, OK. Then a normal unlock by the owner.
- Appearance > Windows Standard (extra large): all names on the desktop whole, at once.
- Double click a .msg, .mdb and .xcf file.

## How to turn it on (all of it is off or unchanged at first)
1. Active Desktop: right click on the desktop > Properties > Web > "Show Web content on my Active Desktop", then New... for a page or picture. A page as wallpaper: Background > Browse.
2. Off again: the same tick; or Folder Options > General > "Use Windows classic desktop".
3. Deny: Properties of a file > Security > a user > tick in the Deny column > Apply, Yes.
4. Toolbar: right click on the toolbar > Customize...
5. ICS: Properties of the shared connection > Sharing > Settings... > Services.
6. IExpress: Start > Run > `iexpress`.

## On an updated machine
Nothing changes by itself: no Active Desktop, toolbars as before, no forwarded service, rights as they are. .xcf, .msg and .mdb open instead of asking (a program the user chose himself stays).
Two things look different without being asked for: whole names with large fonts, and an administrator who unlocks a computer is asked whether to log the user off (before he got a session beside it).
`iexpress` in Start > Run works from the next logon (the Start menu reads its table when it starts).

## Known limits
See TABLE.tsv. A page on the desktop is a picture with links, on purpose: no web code runs behind the icons.
