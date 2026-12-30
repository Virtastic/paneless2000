#!/bin/bash
# Per-user PANELESS setup, run once at a user's first graphical login (autostart).
# Things that live in xfconf/dconf need a running session, so they can't be baked
# into the image directly. Re-run any time with: paneless-session-setup --force
set -u
MARK="$HOME/.config/paneless/applied-v1"
[ "${1:-}" = "--force" ] && rm -f "$MARK"
[ -e "$MARK" ] && exit 0
mkdir -p "$(dirname "$MARK")"
exec >>"$HOME/.config/paneless/setup.log" 2>&1
echo "== $(date) paneless-session-setup"

SHARE=/usr/share/paneless
xs() { xfconf-query -c xsettings -p "$1" --create -t "$2" -s "$3"; }

# Wait for xfsettingsd / panel / desktop to be up before reconfiguring them.
for _ in $(seq 1 30); do
  pgrep -u "$USER" -x xfce4-panel >/dev/null && pgrep -u "$USER" -x xfdesktop >/dev/null && break
  sleep 1
done
sleep 2

# --- Look & feel (theme, icons, cursor, Tahoma 8 with Win2K-style crisp text) ---
xs /Net/ThemeName string PANELESS
xs /Net/IconThemeName string Idk2k
xs /Gtk/CursorThemeName string Chicago95_Standard_Cursors
xs /Gtk/CursorThemeSize int 24
xs /Gtk/FontName string "Tahoma 8"
xs /Gtk/MonospaceFontName string "Monospace 9"
xs /Xft/Antialias int 0
xs /Xft/Hinting int 1
xs /Xft/HintStyle string hintfull
xs /Xft/RGBA string none

# --- HiDPI: the Pixelbook panel is 2400x1600 at 12.3", so a 1:1 Win2K UI would be
# microscopic. Use integer 2x scaling there (keeps the pixel art sharp). ---
width=$(xrandr --current 2>/dev/null | awk '/ connected/ {for(i=1;i<=NF;i++) if ($i ~ /^[0-9]+x[0-9]+\+/) {split($i,a,"x"); print a[1]; exit}}')
if [ "${width:-0}" -ge 2000 ]; then
  echo "high-res panel (${width}px wide): 2x scaling"
  xs /Gdk/WindowScalingFactor int 2
  xs /Gtk/CursorThemeSize int 48
  gsettings set org.mate.interface window-scaling-factor 2 2>/dev/null || true
fi

# --- Wallpaper: Win2K teal, tiled ---
bg="$SHARE/Background.png"
for _ in 1 2 3; do
  props=$(xfconf-query -c xfce4-desktop -l 2>/dev/null | grep -E '/workspace[0-9]+/last-image$')
  [ -n "$props" ] && break; sleep 2
done
if [ -z "$props" ]; then
  for mon in $(xrandr --current | awk '/ connected/ {print $1}'); do
    props+=$'\n'"/backdrop/screen0/monitor$mon/workspace0/last-image"
  done
fi
for p in $props; do
  base="${p%/last-image}"
  xfconf-query -c xfce4-desktop -p "$p" --create -t string -s "$bg"
  xfconf-query -c xfce4-desktop -p "$base/image-style" --create -t int -s 2
  xfconf-query -c xfce4-desktop -p "$base/rgba1" --create -t double -s 0.227 -t double -s 0.431 -t double -s 0.647 -t double -s 1
done
xfconf-query -c xfce4-desktop -p /desktop-icons/icon-size --create -t uint -s 32
xfconf-query -c xfce4-desktop -p /desktop-icons/file-icons/show-home --create -t bool -s false
xfconf-query -c xfce4-desktop -p /desktop-icons/file-icons/show-trash --create -t bool -s false

# --- Win2K desktop icons (My Computer, My Documents, ...) ---
desk="$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")"
mkdir -p "$desk"
for f in "$SHARE"/desktop/*.desktop; do
  t="$desk/$(basename "$f")"
  cp -f "$f" "$t"; chmod +x "$t"
  gio set -t string "$t" metadata::xfce-exe-checksum "$(sha256sum "$t" | cut -d' ' -f1)" 2>/dev/null || true
done

# --- Taskbar: Start button, quick launch, tray, clock (PANELESS panel profile) ---
xfce4-panel-profiles load "$SHARE/PANELESS.tar.bz2" || echo "panel profile load failed"

# --- Window manager: Marco with the Redmond97 Millennium gradient titlebars ---
# (System defaults already point xfce4-session at marco for new sessions; this
#  switches the *current* first session over without a re-login.)
if ! pgrep -u "$USER" -x marco >/dev/null; then
  (marco --replace --no-composite >/dev/null 2>&1 &)
fi

touch "$MARK"
echo "done"
