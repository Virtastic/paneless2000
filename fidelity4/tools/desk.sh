#!/bin/bash
# fidelity4 desktop harness: Xvfb (-displayfd, never an existing display) + the extracted Ubuntu 26.04
# userland (read-only, bwrap) + marco (wmpolish debs) + a 28 px bottom strut dock (stands in for the
# taskbar so the workarea matches the real session) + the REAL xfdesktop 4.20 with the theme dir $TH.
# usage: TH=/path/to/themes NAME=x desk.sh start [scale] | shot out.png | x CMD... | stop
S=/tmp/paneless-scratch
TF=$S/tf; FULL=$TF/full
F=/var/tmp/paneless-fidelity4
NAME=${NAME:-desk}
T=$F/run-$NAME; TH=${TH:-$F/themes}
FD="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
P="$(dirname "$FD")"
case "$1" in
start)
  SC=${2:-1}; RES=${RES:-1024x768}
  "$0" stop
  mkdir -p $T
  Xvfb -displayfd 5 -screen 0 ${RES}x24 -nolisten tcp -noreset 5>$T/dispno >/dev/null 2>&1 & echo $! > $T/xvfb.pid
  for i in $(seq 50); do [ -s $T/dispno ] && break; sleep 0.1; done
  D=:$(cat $T/dispno); echo $D > $T/display
  # Xvfb >= 26 reports its RandR output as 1280x1024 whatever -screen says: make the monitor match the
  # screen (-noreset keeps it: the server would reset when this first client disconnects)
  DISPLAY=$D xrandr --setmonitor eDP-1 ${RES%x*}/300x${RES#*x}/200+0+0 screen >/dev/null 2>&1 || true
  rm -rf $T/home; mkdir -p "$T/home/.config/gtk-3.0" "$T/home/Desktop" "$T/home/My Documents" \
     $T/home/.config/xfce4/xfconf/xfce-perchannel-xml
  printf '[Settings]\ngtk-font-name=Tahoma 8\ngtk-icon-theme-name=Win2K\n' > $T/home/.config/gtk-3.0/settings.ini
  printf 'XDG_DESKTOP_DIR="$HOME/Desktop"\nXDG_DOCUMENTS_DIR="$HOME/My Documents"\n' > $T/home/.config/user-dirs.dirs
  cp $P/theme-fixes/rootfs/etc/xdg/xdg-xubuntu/xfce4/xfconf/xfce-perchannel-xml/xfce4-desktop.xml $T/home/.config/xfce4/xfconf/xfce-perchannel-xml/
  for f in $P/rootfs/usr/share/paneless/desktop/*.desktop "$P/theme-fixes/rootfs/usr/share/paneless/desktop/Internet Explorer.desktop"; do
    cp "$f" "$T/home/Desktop/"; chmod +x "$T/home/Desktop/$(basename "$f")"; done
  cp $TF/fonts.conf $T/fonts.conf
  cat > $T/dock.py <<'EOF'
import gi, sys; gi.require_version('Gtk', '3.0'); gi.require_version('GdkX11', '3.0')
from gi.repository import Gtk, Gdk, GdkX11
import ctypes
w = Gtk.Window(type_hint=Gdk.WindowTypeHint.DOCK); w.set_decorated(False)
s = w.get_screen(); W = s.get_width(); H = s.get_height(); k = w.get_scale_factor()
w.move(0, H - 28); w.set_size_request(W, 28)
w.connect('draw', lambda a, cr: (cr.set_source_rgb(.83, .82, .78), cr.paint()))
w.set_title('f4dock'); w.show_all(); Gtk.main()
EOF
  bwrap --ro-bind $FULL / --dev /dev --proc /proc --tmpfs /tmp --tmpfs /run \
    --ro-bind /tmp/.X11-unix /tmp/.X11-unix \
    --tmpfs /home --bind $T/home /home/User --ro-bind $S/exp/passwd /etc/passwd --ro-bind $S/exp/group /etc/group \
    --ro-bind $TH /usr/share/themes \
    --ro-bind $P/icons/theme/Win2K /usr/share/icons/Win2K \
    --ro-bind $TF/schemas /usr/share/glib-2.0/schemas \
    --ro-bind $S/sysroot/usr/lib/x86_64-linux-gnu /srv \
    --ro-bind $TF/fonts /tmp/x/fonts --ro-bind $TF/fontconf /tmp/x/fontconf --ro-bind $F/mb /tmp/x/mb \
    --ro-bind $T/fonts.conf /tmp/x/fonts.conf $EXTRA_BINDS \
    --bind $T /tmp/t \
    --setenv HOME /home/User --setenv USER User --setenv LOGNAME User --setenv DISPLAY $D --setenv GTK_THEME PANELESS \
    --setenv NO_AT_BRIDGE 1 --setenv FONTCONFIG_FILE /tmp/x/fonts.conf --setenv LANG C.UTF-8 \
    --setenv XDG_RUNTIME_DIR /tmp --setenv XDG_CURRENT_DESKTOP XFCE --setenv PATH /usr/local/bin:/usr/bin:/usr/sbin:/bin \
    --setenv GDK_SCALE $SC --setenv GDK_BACKEND x11 \
    --unsetenv WAYLAND_DISPLAY --unsetenv DBUS_SESSION_BUS_ADDRESS --unsetenv XDG_DATA_DIRS --unsetenv XDG_CONFIG_HOME \
    dbus-run-session -- bash -c "gsettings set org.mate.interface window-scaling-factor $SC; LD_LIBRARY_PATH=/tmp/x/mb:/srv /tmp/x/mb/marco --no-composite >/tmp/t/marco.log 2>&1 & sleep 1; python3 /tmp/t/dock.py >/tmp/t/dock.log 2>&1 & sleep 1; while [ ! -e /tmp/t/strut-ok ]; do sleep 0.2; done; xfdesktop >/tmp/t/xfdesktop.log 2>&1; sleep 1000000" >$T/bw.log 2>&1 &
  echo $! > $T/bw.pid
  rm -f $T/strut-ok; for i in $(seq 50); do id=$(DISPLAY=$D xdotool search --name '^f4dock$' 2>/dev/null | head -1); [ -n "$id" ] && break; sleep 0.2; done
  W=${RES%x*}; DISPLAY=$D xprop -id $id -f _NET_WM_STRUT_PARTIAL 32c -set _NET_WM_STRUT_PARTIAL "0,0,0,$((28*SC)),0,0,0,0,0,0,0,$((W-1))"
  DISPLAY=$D xprop -id $id -f _NET_WM_STRUT 32c -set _NET_WM_STRUT "0,0,0,$((28*SC))"; touch $T/strut-ok
  sleep 5; DISPLAY=$D xprop -root _NET_WORKAREA; echo started $D;;
shot) DISPLAY=$(cat $T/display) import -window root "$2";;
x) shift; DISPLAY=$(cat $T/display) "$@";;
stop) [ -f $T/bw.pid ] && pkill -P $(cat $T/bw.pid) 2>/dev/null; [ -f $T/bw.pid ] && kill $(cat $T/bw.pid) 2>/dev/null; [ -f $T/xvfb.pid ] && kill $(cat $T/xvfb.pid) 2>/dev/null; rm -f $T/bw.pid $T/xvfb.pid; true;;
esac
