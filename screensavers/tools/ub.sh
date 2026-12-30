#!/bin/bash
# Run a command inside the extracted Xubuntu 26.04 image root (bwrap, read-only) with this
# workstream's rootfs bound over it, on a private Xvfb (-displayfd: a free display; existing
# displays are never touched). Mesa llvmpipe provides GL.
#   ub.sh [-r WxH] [-k] cmd...      (-k keeps Xvfb running and prints DISPLAY; ub.sh stop)
S=/tmp/paneless-scratch; F=$S/tf/full; T=$S/ss; mkdir -p $T
P=$(cd "$(dirname "$0")/.." && pwd); R=$P/rootfs; U=/var/tmp/paneless-build/upper
RES=2400x1600
[ "$1" = stop ] && { [ -f $T/xvfb.pid ] && kill $(cat $T/xvfb.pid); rm -f $T/xvfb.pid $T/display; exit 0; }
[ "$1" = -r ] && { RES=$2; shift 2; }
if [ ! -f $T/xvfb.pid ] || ! kill -0 $(cat $T/xvfb.pid) 2>/dev/null || [ "$(cat $T/res 2>/dev/null)" != "$RES" ]; then
  [ -f $T/xvfb.pid ] && kill $(cat $T/xvfb.pid) 2>/dev/null
  Xvfb -displayfd 5 -screen 0 ${RES}x24 -nolisten tcp +extension GLX 5>$T/dispno >$T/xvfb.log 2>&1 & echo $! > $T/xvfb.pid
  for i in $(seq 50); do [ -s $T/dispno ] && break; sleep 0.1; done
  echo :$(cat $T/dispno) > $T/display; echo $RES > $T/res
fi
D=$(cat $T/display)
mkdir -p $T/home/.config/gtk-3.0
printf "[Settings]\ngtk-menu-images=false\ngtk-button-images=false\ngtk-font-name=Tahoma 8\ngtk-icon-theme-name=Win2K\ngtk-theme-name=PANELESS\n" > $T/home/.config/gtk-3.0/settings.ini
TF=$S/tf
exec bwrap --die-with-parent --ro-bind $F / --ro-bind $S/exp/passwd /etc/passwd --ro-bind $S/exp/group /etc/group --dev /dev --proc /proc --tmpfs /tmp --tmpfs /run --tmpfs /mnt \
  --ro-bind /tmp/.X11-unix /tmp/.X11-unix \
  --ro-bind $R /opt \
  --ro-bind $R/usr/local/bin /usr/local/sbin \
  --bind $TF /tmp/x --ro-bind $S/sysroot/usr/lib/x86_64-linux-gnu /srv --ro-bind $TF/schemas /usr/share/glib-2.0/schemas \
  --setenv FONTCONFIG_FILE /tmp/x/fonts.conf --setenv GTK_THEME PANELESS --setenv GSETTINGS_BACKEND keyfile \
  --setenv GDK_SCALE ${GDK_SCALE:-1} --setenv XDG_CURRENT_DESKTOP XFCE \
  --ro-bind-try $U/usr/share/themes /usr/share/themes \
  --ro-bind-try $U/usr/share/icons/Win2K /usr/share/icons/Win2K \
  --ro-bind-try $U/usr/share/fonts/truetype/wine /usr/share/fonts/truetype/wine \
  --ro-bind-try $U/usr/share/fonts/truetype/paneless /usr/share/fonts/truetype/ancient-scripts \
  --tmpfs /home --bind $T/home /home/User --ro-bind $P/.. /mnt/proj --bind $P /mnt/work --ro-bind /usr /mnt/host/usr \
  --setenv HOME /home/User --setenv USER User --setenv LOGNAME User --setenv DISPLAY $D --setenv LANG C.UTF-8 --setenv NO_AT_BRIDGE 1 \
  --setenv LIBGL_ALWAYS_SOFTWARE 1 --setenv PANELESS_SSAVER_LIB /opt/usr/lib/paneless/screensavers --setenv PANELESS_SSAVER_DATA /opt/usr/share/paneless/screensavers --setenv GDK_BACKEND x11 --setenv XDG_RUNTIME_DIR /tmp \
  --setenv PATH /usr/local/sbin:/usr/local/bin:/usr/bin:/bin \
  --unsetenv WAYLAND_DISPLAY --unsetenv XDG_CONFIG_HOME --unsetenv XDG_DATA_DIRS \
  $EXTRA_BINDS "$@"
