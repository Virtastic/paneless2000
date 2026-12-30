#!/bin/bash
# deskmenu test harness (from combos/tools/run.sh): Xvfb (-displayfd, never an existing display) + the
# real Ubuntu 26.04 userland (theme-fixes' extracted rootfs, read-only, via bwrap) + marco + PANELESS theme
# + private D-Bus session, running the REAL xfdesktop 4.20 with libpaneless-deskmenu.so in GTK3_MODULES,
# paneless-explorer --daemon (org.xfce.FileManager) and the build tree's PANELESS tools in /usr/local.
# usage: NAME=x tools/run.sh start [scale] | cmd 'shell line' | shot out.png | x CMD... | stop
S=/tmp/paneless-scratch
TF=$S/tf; FULL=$TF/full
NAME=${NAME:-dm}
T=$S/dmt-$NAME; THEMES=${THEMES:-$S/combos-t/themes}
FD="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
P="$(dirname "$FD")"
L=$S/dm-local          # merged /usr/local (made by tools/mklocal.sh)
case "$1" in
start)
  SC=${2:-1}; RES=${RES:-1024x768}
  "$0" stop
  mkdir -p $T
  Xvfb -displayfd 5 -screen 0 ${RES}x24 -nolisten tcp 5>$T/dispno >/dev/null 2>&1 & echo $! > $T/xvfb.pid
  for i in $(seq 50); do [ -s $T/dispno ] && break; sleep 0.1; done
  D=:$(cat $T/dispno); echo $D > $T/display
  rm -f $T/cmdfifo; mkfifo $T/cmdfifo; : > $T/cmd.log
  rm -rf $T/home; mkdir -p "$T/home/.config/gtk-3.0" "$T/home/Desktop" "$T/home/My Documents/My Pictures" \
     $T/home/.config/xfce4/xfconf/xfce-perchannel-xml $T/home/.local/share/Trash/files $T/home/.local/share/Trash/info
  printf '[Settings]\ngtk-menu-images=false\ngtk-button-images=false\ngtk-font-name=Tahoma 8\ngtk-icon-theme-name=Win2K\n' > $T/home/.config/gtk-3.0/settings.ini
  printf 'XDG_DESKTOP_DIR="$HOME/Desktop"\nXDG_DOCUMENTS_DIR="$HOME/My Documents"\nXDG_PICTURES_DIR="$HOME/My Documents/My Pictures"\nXDG_DOWNLOAD_DIR="$HOME/My Documents"\n' > $T/home/.config/user-dirs.dirs
  cp $P/theme-fixes/rootfs/etc/xdg/xdg-xubuntu/xfce4/xfconf/xfce-perchannel-xml/xfce4-desktop.xml $T/home/.config/xfce4/xfconf/xfce-perchannel-xml/
  for f in $P/rootfs/usr/share/paneless/desktop/*.desktop "$P/theme-fixes/rootfs/usr/share/paneless/desktop/Internet Explorer.desktop"; do
    cp "$f" "$T/home/Desktop/"; chmod +x "$T/home/Desktop/$(basename "$f")"; done
  printf 'hello\n' > "$T/home/Desktop/readme.txt"; mkdir -p "$T/home/Desktop/Projects"
  [ -n "$SEED" ] && (cd "$T/home" && eval "$SEED")     # e.g. SEED='mkdir -p .config/paneless; ...' before xfdesktop starts
  cp $TF/fonts.conf $T/fonts.conf
  bwrap --die-with-parent --ro-bind $FULL / --dev /dev --proc /proc --tmpfs /tmp --tmpfs /run \
    --ro-bind /tmp/.X11-unix /tmp/.X11-unix \
    --tmpfs /home --bind $T/home /home/User --ro-bind $S/exp/passwd /etc/passwd --ro-bind $S/exp/group /etc/group \
    --ro-bind $THEMES /usr/share/themes \
    --ro-bind $P/icons/theme/Win2K /usr/share/icons/Win2K \
    --ro-bind $TF/schemas /usr/share/glib-2.0/schemas \
    --ro-bind $S/sysroot/usr/lib/x86_64-linux-gnu /srv \
    --ro-bind $TF/fonts /tmp/x/fonts --ro-bind $TF/fontconf /tmp/x/fontconf --ro-bind $TF/bin /tmp/x/bin \
    --ro-bind $T/fonts.conf /tmp/x/fonts.conf \
    --ro-bind $L /usr/local --ro-bind $FD/tools /tmp/dm \
    --ro-bind $S/dm-share /usr/share/paneless \
    --ro-bind $P/explorer/rootfs/usr/lib/paneless-explorer /tmp/x/explorer \
    --ro-bind $P/shell2/rootfs/usr/lib/paneless-shell2 /tmp/x/shell2 \
    --ro-bind $P/cpl2/rootfs/usr/lib/paneless/cpl2 /tmp/x/cpl2 \
    $EXTRA_BINDS \
    --bind $T /tmp/t \
    --setenv HOME /home/User --setenv USER User --setenv LOGNAME User --setenv DISPLAY $D --setenv GTK_THEME PANELESS \
    --setenv NO_AT_BRIDGE 1 --setenv GTK_OVERLAY_SCROLLING 0 --setenv FONTCONFIG_FILE /tmp/x/fonts.conf --setenv LANG C.UTF-8 \
    --setenv XDG_RUNTIME_DIR /tmp --setenv XDG_CURRENT_DESKTOP XFCE --setenv PATH /usr/local/bin:/usr/bin:/usr/sbin:/bin \
    --setenv PANELESS_EXPLORER_DIR /tmp/x/explorer --setenv PANELESS_SHELL2_LIB /tmp/x/shell2 --setenv PANELESS_CPL2_LIB /tmp/x/cpl2 --setenv PANELESS_NET_LIB /usr/local/lib/paneless/network \
    --setenv GDK_SCALE $SC --setenv GDK_BACKEND x11 \
    --unsetenv WAYLAND_DISPLAY --unsetenv DBUS_SESSION_BUS_ADDRESS --unsetenv XDG_DATA_DIRS --unsetenv XDG_CONFIG_HOME \
    dbus-run-session -- bash -c "gsettings set org.mate.interface window-scaling-factor $SC; LD_LIBRARY_PATH=/srv /tmp/x/bin/marco --no-composite >/tmp/t/marco.log 2>&1 & sleep 1; paneless-explorer --daemon >/tmp/t/explorer.log 2>&1 & ${DMENV} GTK3_MODULES=${MODS:-/usr/local/lib/paneless/branding/libpaneless-about.so:/usr/local/lib/paneless/theme-fixes/libpaneless-msgbox.so:/usr/local/lib/paneless/filedlg/libpaneless-filedlg.so:/usr/local/lib/paneless/combos/libpaneless-combos.so}:/usr/local/lib/paneless/deskmenu/libpaneless-deskmenu.so xfdesktop >/tmp/t/xfdesktop.log 2>&1 & while true; do if read -r line < /tmp/t/cmdfifo; then bash -c \"\$line\" >>/tmp/t/cmd.log 2>&1 & fi; done" >$T/bw.log 2>&1 &
  echo $! > $T/bw.pid; sleep 4; echo started $D;;
cmd) shift; timeout 5 bash -c "echo \"\$1\" > $T/cmdfifo" _ "$*";;
shot) DISPLAY=$(cat $T/display) import -window root "$2";;
x) shift; DISPLAY=$(cat $T/display) "$@";;
stop) desc() { for c in $(ps -o pid= --ppid $1); do desc $c; echo $c; done; }   # only our own bwrap tree, by PID
  [ -f $T/bw.pid ] && { kill $(desc $(cat $T/bw.pid)) 2>/dev/null; kill $(cat $T/bw.pid) 2>/dev/null; }; [ -f $T/xvfb.pid ] && kill $(cat $T/xvfb.pid) 2>/dev/null; rm -f $T/bw.pid $T/xvfb.pid; true;;
esac
