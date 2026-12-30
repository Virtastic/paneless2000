# screensavers/ — Windows 2000 screen savers for PANELESS

Win2K screen savers built as X11 hacks in pure Python, using ctypes over libX11/libGL/GLX plus Pango/Cairo through gi.
There is no compiled code and nothing to install from pip. They run inside xfce4-screensaver 4.20 (XSCREENSAVER_WINDOW), in the
cpl2 Display tab preview (`-window-id`), or full screen on their own (`/s`).

| Win2K name | id | Settings dialog |
|---|---|---|
| (None) | — | default |
| 3D FlowerBox (OpenGL) | flowerbox | sliders and checkboxes |
| 3D Flying Objects (OpenGL) | flyingobjects | sliders |
| 3D Maze (OpenGL) | maze | sliders |
| 3D Pipes (OpenGL) | pipes | full Win2K layout |
| 3D Text (OpenGL) | text3d | full Win2K layout (default text "Windows 2000") |
| Beziers | beziers | sliders |
| Blank Screen | blank | "no options" message box |
| Logon Screen Saver | logon | "no options" message box |
| Marquee Display | marquee | full Win2K layout (Format Text..., Text Test strip) |
| Mystify | mystify | sliders |
| Starfield Simulation | starfield | sliders |

Channels is skipped, as instructed.

## Packages
None new. They use python3, python3-gi, python3-gi-cairo, gir1.2-gtk-3.0, gir1.2-pango-1.0, libgl1 (Mesa) and xfce4-screensaver,
all already in the image. They run on iris (HD 615) and llvmpipe.

## chroot-setup.sh
```sh
cp -a "$SRC/screensavers/rootfs/." /          # -a keeps the libexec symlink
chmod 755 /usr/local/bin/paneless-ssaver /usr/local/bin/paneless-screensaver-apply /usr/local/bin/paneless-screensaver-lockd
```
Optional: remove the stock xfce theme files (`/usr/share/applications/screensavers/xfce-*.desktop`, `popsquares`, `floaters`) so that
xfce4-screensaver-preferences lists only the Win2K savers. This is cosmetic, because cpl2 is the real UI.

## paneless-session-setup (first login)
```sh
paneless-screensaver-apply --saver none --wait 15 --password off --if-unset
```
This sets the Win2K defaults: (None), Wait 15 minutes, not password protected. It always keeps `/lock/enabled=false`, so
light-locker/LightDM stays the only locker, as the security/ workstream requires.

## Files
| Path | Purpose |
|---|---|
| `/usr/local/bin/paneless-ssaver <id> [args]` | Launcher. Args: `/s` full screen (exits on key, click or mouse move), `/c` Setup dialog, `/p N` or `--preview N` or `-window-id N` embed into an X window (auto-preview under 400x300; 20 fps cap), `--window WxH`, `--snapshot F --frames N --seed N` for tests |
| `/usr/libexec/xfce4-screensaver/paneless-ssaver` | Symlink. **Required**: xfce4-screensaver only runs an Exec that lives in its engine dir (find_command) |
| `/usr/lib/paneless/screensavers/` | Engine: `xgl.py` (X11/GLX ctypes), `common.py` (CLI, config, main loop), `ss_<id>.py`, `settings.py` (GTK3 dialogs), `gl3d.py`, `gfx2d.py`, `textimg.py`, `text3d_geom.py` |
| `/usr/share/applications/screensavers/paneless-<id>.desktop` | xfce4-screensaver themes. Theme id `screensavers-paneless-<id>` |
| `/usr/share/paneless/screensavers/<id>.desktop` | **Descriptors for the cpl2 Display tab**: `Name` (exact Win2K name), `Exec`, `X-Paneless-Id`, `X-Paneless-Theme`, `X-Paneless-Configure` (`... /c`), `X-Paneless-HasSettings`, `X-Paneless-Preview` (`... --preview %w`), `X-Paneless-Fullscreen` (`... /s`) |
| `/usr/share/paneless/screensavers/logon-panel-{1,2,3}x.png` | Logon saver panel, rendered from `plymouth/render_hires.py` and `assets/reference/*.svg` by `tools/render_logon.py` |
| `/usr/local/bin/paneless-screensaver-apply` | `--saver ID\|none --wait MIN --password on\|off [--if-unset] [--query]`. Writes the xfconf `xfce4-screensaver` keys |
| `/usr/local/bin/paneless-screensaver-lockd` + `/etc/xdg/autostart/paneless-screensaver-lockd.desktop` | Maps "Password protected" to `paneless-lock` (see below) |

User settings live in `~/.config/paneless/screensavers/<id>.ini`, section `[Settings]`.

## cpl2 Display tab: requested changes (not edited; outside my folder)
cpl2's `display.py` already reads `Name`/`Exec`/`X-Paneless-Theme`/`X-Paneless-Configure`/`NoDisplay` from these descriptors. Two changes:
1. **Do not write `/lock/enabled = <password>`.** That turns on xfce4-screensaver's own locker and conflicts with light-locker.
   Either call `paneless-screensaver-apply --saver <id|none> --wait <min> --password on|off` on Apply (simplest), or set only
   `/lock/saver-activation/enabled`. Until cpl2 changes, lockd repairs this: if it sees `/lock/enabled=true`, it moves the
   value to saver-activation and resets `/lock/enabled` to false within about 30 s.
2. The preview may use `X-Paneless-Preview` (`%w` is the window XID). Appending `-window-id 0x..` to `Exec` also works,
   because preview mode turns on automatically in a small window.

## Locking design ("Password protected")
xfce4-screensaver runs the saver with its own lock disabled. `paneless-screensaver-lockd` listens for the
`org.xfce.ScreenSaver.ActiveChanged` signal. When the saver is dismissed and `/lock/saver-activation/enabled` is true, it runs
`paneless-lock` (light-locker / Computer Locked), which matches Win2K's "unlock after the screen saver" flow.
- **Gap:** the desktop is visible for a fraction of a second between dismissal and the lock screen. For strict
  security, set `LockWhen=activate` in `~/.config/paneless/screensaver.conf` under `[ScreenSaver]`. That locks as the saver
  starts (light-locker then covers it, so the saver is not seen).
- Test overrides: `PANELESS_LOCK_CMD`, `PANELESS_SSAVER_LIB`, `PANELESS_SSAVER_DATA`.

## Tests (tools/; Xvfb with -displayfd and llvmpipe inside a bwrap of the extracted Ubuntu 26.04 root; no existing display touched)
- `shoot-all.sh [ids]`: 2400x1600 stills and 152x112 previews. `compare-all.sh`: builds `screenshots/compare-*.png`.
- `dlg.sh`: captures the Setup dialogs under marco with the PANELESS theme.
- `xss-test.sh logon`: end-to-end with the real xfce4-screensaver 4.20.1. Passed: the saver started as
  `/usr/libexec/xfce4-screensaver/paneless-ssaver logon` and was visible on screen.
- `lockd-test.sh`: passed. No lock while active, exactly 1 lock after dismiss when protected, 0 when unprotected,
  `/lock/enabled` forced back to false.
- `/s` exit on mouse move and on key press: verified.
- CPU over 10 s at 1200x800 on llvmpipe (software GL; real HD 615 is lighter): logon/blank about 0.01 s, starfield 0.1 s,
  mystify 0.12 s, marquee/text3d 0.18 s, beziers 0.23 s, flowerbox 0.25 s, pipes 0.49 s. That is 1-5% of one core.

## Known gaps
- 3D Text: Win2K's real default text is "OpenGL" (refs). "Windows 2000" is used, as specified. Change it in one line: `DEFAULTS["Text"]` in `ss_text3d.py`.
- "Marquee Display" and "Starfield Simulation" are the names I recall from the Win2K list. The refs do not show the list text clearly.
- 3D Pipes: palette is the saturated sspipes set (red, green, cyan, yellow, blue, magenta, grey). Flex pipes and Textured surface fall back to Standard/Solid. In "Multiple" mode, pipes grow one after another, not concurrently.
- 3D Text Texture/Reflection surfaces and 3D Maze rats and objects (OpenGL logo, rat, spinning boxes) are not implemented. The maze textures are cleaner and brighter than Win2K's dithered 16-bit ones.
- 3D Flying Objects: only the default "Windows logo" style (waving flag). The trail squares are flat, not rounded and shaded.
- Setup dialogs were compared only against 240x180 video frames (no high-res refs exist online). Layout, groups and the
  OK/Cancel stacked top-right match. Exact pixel offsets are unverified.
