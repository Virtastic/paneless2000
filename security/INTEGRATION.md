# security/: Windows Security, Task Manager, Computer Locked

## What it delivers (`rootfs/`, copy over `/`)
| Path | Purpose |
|---|---|
| `usr/local/bin/paneless-security` | Ctrl+Alt+Del: Win2K "Windows Security" over a plain #3A6EA5 Winlogon-style backdrop (single instance via flock) |
| `usr/local/bin/paneless-taskmgr` | Win2K Task Manager (Applications / Processes / Performance, real /proc data, Wnck window list, tray CPU icon) |
| `usr/local/bin/paneless-lock` | Lock Computer: `light-locker-command -l` → fallbacks xfce4-screensaver-command --lock → loginctl lock-session. Never calls xflock4 (xflock4 calls it) |
| `usr/local/lib/paneless/security/*.py` | w2k.py (shared Win2K drawing kit), security_dialog.py, taskmgr.py, changepw.py (Change Password via `passwd` on a PTY), lockscreen.py (Computer Locked / Unlock Computer), paneless-greeter-lockaware.py |
| `usr/share/paneless/security/` | banner/stripe 1x+2x, original Win2K SP4 icons (msgina lock/keys, taskmgr, 12 CPU tray icons) |
| `usr/share/xgreeters/paneless-greeter-lockaware.desktop` + `etc/lightdm/lightdm.conf.d/70-paneless-security.conf` | LightDM greeter entry point that shows Computer Locked when LightDM sets the lock hint |
| `usr/share/applications/paneless-taskmgr.desktop` | Start menu entry "Task Manager" |
| `usr/share/glib-2.0/schemas/92_paneless-security.gschema.override` | light-locker defaults (lock on suspend) |

## Packages (Ubuntu 26.04 archive)
Add to the chroot install list: **`light-locker`** (universe, 1.8.0-3ubuntu4).
Already in the Xubuntu 26.04 manifest (keep): python3-gi, python3-gi-cairo, python3-cairo, gir1.2-gtk-3.0,
gir1.2-wnck-3.0, python3-psutil, lightdm, passwd, xfce4-session.

## chroot-setup.sh lines
```sh
apt-get install -y --no-install-recommends light-locker
cp -a "$S/security/rootfs/." /
chmod 755 /usr/local/bin/paneless-security /usr/local/bin/paneless-taskmgr /usr/local/bin/paneless-lock \
          /usr/local/lib/paneless/security/*.py
glib-compile-schemas /usr/share/glib-2.0/schemas
# optional: hide the stock task manager from menus
[ -f /usr/share/applications/xfce4-taskmanager.desktop ] && \
  sed -i '/^\[Desktop Entry\]/a NoDisplay=true' /usr/share/applications/xfce4-taskmanager.desktop
```
The lightdm drop-in sets `greeter-session=paneless-greeter-lockaware`. It loads
`/usr/share/paneless-greeter/paneless-greeter.py` (logon-browser/) **unchanged** and wraps only its `Greeter` class
(lock hint → lockscreen.LockScreen, otherwise the normal logon). Any load error falls back to exec'ing the PANELESS
greeter, then lightdm-gtk-greeter. If the merge order puts logon-browser's own drop-in after 70-, rename this one
(e.g. 90-) so it wins. Alternative (4 lines in their `main()`): `if backend.g.get_lock_hint(): lockscreen.LockScreen(backend, conf, scale)`.

## Per-user xfconf (paneless-session-setup)
**Replace** line 41 (`<Primary><Alt>Delete` = paneless-shutdown, set by sounds/) with:
```sh
ks() { xfconf-query -c xfce4-keyboard-shortcuts -p "/commands/custom/$1" --create -t string -s "$2"; }
ks "<Primary><Alt>Delete"   paneless-security
ks "<Primary><Alt>KP_Delete" paneless-security
ks "<Primary><Shift>Escape" paneless-taskmgr
ks "<Super>l"               paneless-lock
xfconf-query -c xfce4-session -p /general/LockCommand --create -t string -s paneless-lock
xfconf-query -c xfce4-screensaver -p /lock/enabled --create -t bool -s false   # avoid a second (non-Win2K) lock dialog
```
(If sounds/INTEGRATION.md line 138 is applied elsewhere, drop that line too.) Log Off / Shut Down in Windows
Security still go through sounds' `shutdown-dialog.py` + `paneless-shutdown`.

## Locker choice
light-locker + LightDM: the greeter runs on its own VT, the session display is blanked by light-locker, and PAM
authentication happens in LightDM, so a crash in our Python can only leave the session locked, never unlocked.
xfce4-screensaver (Xubuntu default) compiles its lock UI into a GResource, so it can only be CSS-themed, not made 1:1.
`dm-tool lock` alone is insecure (VT switch back). Tablet mode: a tap on Computer Locked stands in for Ctrl-Alt-Del.

## Tests / QA
`tools/xrun.sh` (Xvfb :94 + marco from the build tree), `tools/shoot-*.sh`, `tools/compare.py`. Side-by-sides:
`screenshots/compare-*.png`; references and URLs in `refs/SOURCES.md`. Change Password PTY driver tested against a
pam_unix-wording fake `passwd` (ok / bad old password / policy rejection all mapped correctly).

## Known gaps (outside security/)
- marco "Redmond97 Millennium" caption is 16 px (Win2K 18 px) and reserves a system-menu icon slot; Task Manager and other WM-framed windows sit 2 px higher. The msgina dialogs (Windows Security, Change Password and their message boxes) avoid this by drawing their own exact frame and caption (undecorated, dragged by the caption).
- sounds' Log Off Windows prompt uses "Log Off"/"Cancel"; real Win2K uses "Yes"/"No".
- The in-session Ctrl+Alt+Del is an ordinary X key grab, not a trusted path (the lock screen itself is secure).
