# NetMeeting 3.01, Remote Desktop Sharing, camera window

Off until its user starts it: no service, no group, no polkit action, no new package. Nothing listens before that.

## Merge
1. `rootfs/<part>/` three ways into the same parts (`merge-part.py`). New files: all under `appsnew/`. Changed files (patches/):
   `startmenu` paneless-startmenu, `shell3` programs.txt, `everyday` paneless-help and contents.txt, `cpl2` printers.py, `explorer` props.py, `winelook` apply-look.
   `apply-look` already lies on top of the merged `input` part; it only adds `conf` to W2KAPPS. `LOOK_VERSION` must go up by one.
2. Launchers `appsnew/.../usr/local/bin/{conf,mnmsrvc,paneless-camera}` need mode 755.
3. The build has to run update-mime-database /usr/share/mime (new types .cnf, .nmw), update-desktop-database /usr/share/applications (callto:) and gtk-update-icon-cache after copying appsnew/.
4. The list of programs with a busy pointer in chroot-setup.sh needs nothing: `StartupNotify` is in the .desktop files.
5. Shortcuts of the first start are marked with shortcuts.trust(). `appsnew/` in CLAUDE.md still says NetMeeting is left out. Phone Dialer's Internet Call works with it as it is (`conf callto:ADDRESS`).

## Parts (`appsnew/rootfs/usr/lib/paneless-accessories/w2k/`)
| File | What |
|---|---|
| `nm/sip.py`, `net.py`, `link.py`, `phone.py` | calls (SIP, RTP), data line, passwords, meetings; own thread, no GTK |
| `nm/media.py` | GStreamer: sound, picture, devices, levels |
| `nm/main.py`, `ui.py`, `dialogs.py`, `wizard.py` | windows, from the CD's templates and texts (`usr/share/paneless/cpl2/dlg/{conf,nm*,mnmsrvc,dcap32}`) |
| `nm/chat.py`, `files.py`, `board.py`, `wbdoc.py`, `share.py` | the four tools |
| `nm/sharer.py`, `xcap.py`, `rds.py`, `watch.py` | sharing side, its picture helper, Remote Desktop Sharing (`mnmsrvc`), lock and console switch (logind) |
| `camera.py` | camera window (`paneless-camera`) |
Settings and SpeedDials: `~/.config/paneless/netmeeting/` (0600). Received files: `~/NetMeeting Received Files` unless changed.

## Rules to keep
- Ports: 5060 (UDP, TCP), 5061 (TLS), 1503 (only while an accepted call is awaited), UDP 49152 to 65150. The image has no active firewall; a user who turns one on must open these.
- The key `f` in a message of `link.py` is the sender: a tool must not use it for anything else (it cost the 2x scale of shared windows once).
- Every call, file and request for control is a question; those boxes have `paneless-no-letter-keys` and never take the focus. Names from the other side go through `clean()`.
- Passwords only over TLS: a meeting with a password is always a secure one. Secure call = data only, over TLS; its window says that calls with sound and picture are not encrypted. Do not make it promise more.
- Remote Desktop Sharing never unlocks: refused while locked, `paneless-lock` at the end. Locking or another console ends it, every sharing, camera and microphone.
- A link lives as long as its call (`Call.over` -> `Conf.cut`). Keys for one shared program: only what `Share.fits` in xcap.py allows; a new desktop shortcut needs nothing, a new allowed key a run of `fits.py`.
- `files.py` SAFE: what "Open" may open, by name and by content. Never add a type that Wine or a script runner takes.

## Test after merging
1. New user: `ss -lntu` shows none of the ports; Start > Programs > Accessories > Communications > NetMeeting: first-run wizard to the end; ports open; Call > Exit: closed.
2. Two machines on one network: call by computer name, Chat, Whiteboard, File Transfer, Sharing with Request Control, Hang Up.
3. `tests/`: `push.sh NAME`, `devs.sh`, then `core.py`, `media.py`; `two.sh`, `call.sh`, `gui.py`; `share1.sh`, `share2.py` (press a key at "NOW A LOCAL KEY"); `gui2.sh`; `machines.sh M1 M2` (two machines).
4. `tests/review/` (the review's findings): `names.py` (doubled or undefined names), `fits.py net1.py media1.py win1.py keys3.py second.py dialer.py shortcut.py` in the session, `logon.sh lock.sh lock2.sh dialer.sh` as root, `devs.sh` again after a lock.

## For the owner's guide
1. Start > Programs > Accessories > Communications > NetMeeting; fill in the name and go through the Audio Tuning Wizard (a headset avoids echo).
2. Type the other computer's name or address, press Enter. The other side clicks Accept.
3. The four buttons at the bottom: Share Program, Chat, Whiteboard, Transfer Files. The button under the picture sends your camera.
4. Received files: File Transfer > File > Open Received Folder.
5. Tools > Remote Desktop Sharing: wizard, password; then Call > Exit and Activate Remote Desktop Sharing. Off again: untick it there.
6. Works on one network; over the Internet the other computer must be reachable (VPN or router). SIP programs of today can call and be called.
7. Camera alone: Control Panel > Scanners and Cameras, double-click the camera.

## An updated machine
The entry appears in the Start menu, nothing starts, nothing listens. No settings are changed. Removing the update leaves `~/.config/paneless/netmeeting`; if Remote Desktop Sharing was on, also a dead line in `~/.config/autostart`.
