# Integrating the Windows 2000 sound layer into the PANELESS image

Nothing outside `sounds/` has been changed. The main build needs the edits below.
Paths assume the existing layout: `build.sh` stages files into `/tmp/paneless-stage` (`$S`
inside `chroot-setup.sh`).

## What's in `sounds/`

```
sounds/
  wav/                      original C:\WINNT\Media WAVs (+ wav/utopia/), byte-identical to the Win2K CD
  theme/Windows2000/        freedesktop sound theme: index.theme + stereo/*.wav (+ symlinks) + *.disabled
  tools/build-theme.sh      regenerates theme/Windows2000 from wav/ (already run; output committed)
  rootfs/                   files to copy to / (mirrors absolute paths)
    etc/paneless/sounds.conf                         LOGON_SOUND / LOGOFF_SOUND / LOGOFF_MAX_SECONDS switches
    etc/xdg/autostart/paneless-session-sounds.desktop
    usr/local/bin/paneless-session-sounds            logon sound + fallback logoff watcher (D-Bus)
    usr/local/bin/paneless-shutdown                  Win2K Shut Down / Log Off dialogs -> sound -> xfce4-session-logout
    usr/local/lib/paneless/sound-lib.sh              shared play/timeout/no-audio logic
    usr/local/lib/paneless/shutdown-dialog.py        GTK3 "Shut Down Windows" / "Log Off Windows" dialogs
    usr/local/share/applications/xfce4-session-logout.desktop  overrides the stock entry -> paneless-shutdown
    usr/local/share/applications/paneless-logoff.desktop         "Log Off..." entry
  SOURCES.md  SCHEME.md  INTEGRATION.md
```

## How the session hooks work

- **Logon ("Start Windows")**: `/etc/xdg/autostart/paneless-session-sounds.desktop` starts
  `paneless-session-sounds` at each XFCE login. It waits until `xfce4-panel` and `xfdesktop` are
  running (the desktop is on screen), waits up to 15 s for PipeWire/PulseAudio, then plays
  `desktop-login` (Windows Logon Sound.wav, 5.5 s). If there is no audio it gives up quietly.
- **Log Off / Shut Down / Restart ("Exit Windows")**: the reliable path is `paneless-shutdown`.
  It shows a Win2K-style "Shut Down Windows" dialog ("What do you want the computer to do?":
  Log off *user* / Shut down / Restart / Stand by / Hibernate, and it remembers the last choice) or the
  "Log Off Windows" confirmation. Then it plays `desktop-logout` (Windows Logoff Sound.wav,
  3.9 s) **synchronously**, capped by `timeout` at `LOGOFF_MAX_SECONDS` (default 5), and only then runs
  `xfce4-session-logout --logout|--halt|--reboot`. Stand by / Hibernate are silent, as in Win2K.
  With no audio server the sound step returns immediately, so logout is never held up.
  Direct flags (`--logout`, `--halt`, `--reboot`, `--suspend`, `--hibernate`) skip the dialog,
  for panel buttons, keyboard shortcuts and scripts.
- **Fallback**: after the logon sound, `paneless-session-sounds` keeps running `gdbus monitor` on
  `org.xfce.SessionManager`. When `StateChanged(…, 3)` arrives (xfce4-session has started shutting
  down) and `paneless-shutdown` has not already played the sound (checked via the
  `$XDG_RUNTIME_DIR/paneless-logoff-sound-played` marker), it plays the sound. This covers the stock
  dialog, the power button and raw `xfce4-session-logout`. It cannot delay the session, so the sound
  may get cut off. That is why the menu entries go through `paneless-shutdown`.
- If `python3-gi`/GTK3 is missing, `paneless-shutdown` falls back to the stock `xfce4-session-logout`
  dialog, and the fallback watcher handles the sound.
- Strict clean-install Win2K was silent at logoff (see SCHEME.md note 1). Set `LOGOFF_SOUND=0`
  in `/etc/paneless/sounds.conf` (or per user in `~/.config/paneless/sounds.conf`) for that.
  Both hooks also respect Settings > Appearance > "Enable event sounds" (`/Net/EnableEventSounds`).

## 1. `build.sh`: stage the folder

Next to the other `cp -a "$HERE/…" "$STAGE/…"` lines (around line 74):

```bash
cp -a "$HERE/sounds" "$STAGE/sounds"
```

## 2. `chroot-setup.sh`: packages

Add to `PKGS=( … )` (all exist in Ubuntu; the existing availability check skips any that don't):

```bash
  libcanberra-gtk3-module gnome-session-canberra sound-theme-freedesktop   # event sounds: GTK module, canberra-gtk-play, fallback theme
  pulseaudio-utils pipewire-bin alsa-utils                                 # pactl/paplay, pw-play, aplay (fallback players)
  python3-gi gir1.2-gtk-3.0 libglib2.0-bin                                 # Win2K Shut Down dialog, gdbus
```

(Xubuntu normally pulls most of these in already. Listing them makes the build robust to
`--no-install-recommends`.)

- `libcanberra-gtk3-module` ships `/etc/X11/Xsession.d/52libcanberra-gtk3-module_add-to-gtk-modules`,
  which loads the module into every GTK3 app. That is what makes message boxes play chord.wav
  and the GTK bell play ding.wav.
- `gnome-session-canberra` provides `/usr/bin/canberra-gtk-play`. Its GNOME login/logout hooks sit in
  `/usr/share/gnome/…`, which XFCE does not read, so the sound won't play twice. To be safe, add the guard in step 3.

## 3. `chroot-setup.sh`: install files

Add a block **before** the existing `cp -a "$S/rootfs/." /` line or right after it (order doesn't matter;
no file names collide):

```bash
log "Windows 2000 sound scheme"
install -d /usr/share/sounds/Windows2000
cp -a "$S/sounds/theme/Windows2000/." /usr/share/sounds/Windows2000/        # keeps the relative symlinks
install -d /usr/share/paneless/media                                           # the C:\WINNT\Media equivalent
cp -a "$S/sounds/wav/." /usr/share/paneless/media/
cp -a "$S/sounds/rootfs/." /
chmod 755 /usr/local/bin/paneless-session-sounds /usr/local/bin/paneless-shutdown /usr/local/lib/paneless/shutdown-dialog.py
chmod 644 /usr/local/lib/paneless/sound-lib.sh /etc/paneless/sounds.conf
# never let a distro login-sound autostart double up with ours
for f in /etc/xdg/autostart/libcanberra-login-sound.desktop; do
  [ -e "$f" ] && ! grep -q '^NotShowIn=.*XFCE' "$f" && echo 'NotShowIn=XFCE;' >> "$f"
done
# Do NOT install PANELESS's sounds/chicago95-startup.desktop or the Chicago95 sound theme (Win95 sounds).
```

System-wide default for new users and the live session (in the existing "Xubuntu defaults -> PANELESS"
block, which already edits `$X/xsettings.xml`). This sets the values if the properties exist and
adds them under `<property name="Net">` if they don't:

```bash
python3 - "$X/xsettings.xml" <<'EOF'
import re, sys
p = sys.argv[1]; s = open(p).read()
want = {"SoundThemeName": ('string', 'Windows2000'),
        "EnableEventSounds": ('bool', 'true'),
        "EnableInputFeedbackSounds": ('bool', 'false')}
for name, (typ, val) in want.items():
    pat = r'<property name="%s" type="[^"]*" value="[^"]*"/>' % name
    new = '<property name="%s" type="%s" value="%s"/>' % (name, typ, val)
    if re.search(pat, s):
        s = re.sub(pat, new, s)
    else:
        s = re.sub(r'(<property name="Net" type="empty">)', r'\1\n    ' + new, s, count=1)
open(p, "w").write(s)
EOF
```

## 4. `rootfs/usr/local/bin/paneless-session-setup`: per-user first-login lines

Add after the "Look & feel" `xs …` lines:

```bash
# --- Sounds: Windows 2000 default scheme (libcanberra / freedesktop sound theme) ---
xs /Net/SoundThemeName string Windows2000
xs /Net/EnableEventSounds bool true
xs /Net/EnableInputFeedbackSounds bool false      # Win2K had no click/hover sounds
xs /Gtk/Modules string canberra-gtk-module        # belt and braces with the Xsession.d hook
# Marco (the WM) and MATE bits read the MATE sound keys, not xsettings
gsettings set org.mate.sound theme-name 'Windows2000' 2>/dev/null || true
gsettings set org.mate.sound event-sounds true 2>/dev/null || true
gsettings set org.mate.sound input-feedback-sounds false 2>/dev/null || true
# Ctrl+Alt+Del -> Win2K Shut Down dialog (with logoff sound) instead of the stock XFCE dialog
xfconf-query -c xfce4-keyboard-shortcuts -p "/commands/custom/<Primary><Alt>Delete" --create -t string -s paneless-shutdown
```

(If `/Gtk/Modules` is already used for something else, append `:canberra-gtk-module` to the existing value
instead of overwriting it.)

## 5. Menu / panel wiring

- The PANELESS Start menu (`xfce-applications.menu`) already lists `xfce4-session-logout.desktop`.
  `/usr/local/share/applications/xfce4-session-logout.desktop` has the same file name and comes
  earlier in Xubuntu's `XDG_DATA_DIRS` (`…:/usr/local/share:/usr/share:…`), so that entry becomes
  **"Shut Down..."** and runs `paneless-shutdown`. No menu edits are needed.
  - Check after build: `grep -l paneless-shutdown $(echo "$XDG_DATA_DIRS" | tr : '\n' | sed 's|$|/applications/xfce4-session-logout.desktop|') 2>/dev/null | head -1`
    should print the `/usr/local/share/...` path first.
- The optional **"Log Off..."** entry is `paneless-logoff.desktop`. To show it in the Start menu as Win2K did
  (with "Display Logoff" on), add `<Filename>paneless-logoff.desktop</Filename>` right before the
  `xfce4-session-logout.desktop` line at the end of the top-level `<Layout>` in
  `/etc/skel/.config/menus/xfce-applications.menu`.
- If a panel "Action Buttons" plugin or whiskermenu commands are ever enabled, point them at the wrapper:
  ```bash
  xfconf-query -c xfce4-panel -p /plugins/plugin-5/command-logoutuser --create -t string -s "paneless-shutdown --logoff-prompt"
  xfconf-query -c xfce4-panel -p /plugins/plugin-5/command-logout     --create -t string -s "paneless-shutdown"
  xfconf-query -c xfce4-panel -p /plugins/plugin-5/command-shutdown   --create -t string -s "paneless-shutdown --halt"
  xfconf-query -c xfce4-panel -p /plugins/plugin-5/command-restart    --create -t string -s "paneless-shutdown --reboot"
  ```
  (The current PANELESS profile hides whiskermenu's command buttons and has no actions plugin.)
- Power button: xfce4-power-manager's "Ask" goes through xfce4-session's own dialog, so the sound comes from
  the fallback watcher and may be clipped. Win2K's power button shut down straight away. To match that and
  keep the full sound, bind the button to the wrapper via keyd/acpid, or set
  `xfconf-query -c xfce4-power-manager -p /xfce4-power-manager/power-button-action -s 4` (shutdown)
  and accept the fallback.

## 6. Test on the built image

```bash
canberra-gtk-play -i dialog-error        # chord.wav
canberra-gtk-play -i bell-window-system  # ding.wav
canberra-gtk-play -i trash-empty         # recycle.wav
canberra-gtk-play -i window-minimized    # "Failed to play sound: Sound disabled" (correct, silent in Win2K)
zenity --error --text test 2>/dev/null || python3 -c 'import gi;gi.require_version("Gtk","3.0");from gi.repository import Gtk;d=Gtk.MessageDialog(message_type=Gtk.MessageType.ERROR,buttons=Gtk.ButtonsType.OK,text="test");d.run()'   # chord
paneless-shutdown        # Win2K dialog; Cancel does nothing, Log off plays the 3.9 s sound then ends the session
```

At login you should hear Windows Logon Sound.wav once the taskbar and desktop are up.
