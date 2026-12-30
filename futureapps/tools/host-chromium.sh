#!/bin/bash
# host-chromium.sh [args]: the Chromium already installed on the build host, as a stand-in for Chrome/Electron, on the
# harness display (run.sh start first): throwaway profile, no network, no sound, host file system read-only, PANELESS theme,
# icons, fonts and GTK modules from the image layer. PREFS=file: copied in as initial_preferences next to the binary's profile.
S=/tmp/paneless-scratch; T=$S/fa/t-${NAME:-a}; L=$S/la/layer; FD="$(cd "$(dirname "$0")/.." && pwd)"
H=$S/fa/chome; [ -n "$KEEP" ] || rm -rf $H; mkdir -p $H/.themes $H/.icons $H/.local/share $H/run; chmod 700 $H/run
exec bwrap --ro-bind / / --overlay-src /usr --overlay-src $S/fa/cov --ro-overlay /usr --dev /dev --proc /proc --tmpfs /tmp --ro-bind /tmp/.X11-unix /tmp/.X11-unix --tmpfs /run --tmpfs /home \
  --bind $H /home/User --ro-bind $L/usr/share/themes/PANELESS /home/User/.themes/PANELESS --ro-bind $S/fa/pr/usr/share/icons/Win2K /home/User/.icons/Win2K \
  --ro-bind $S/fa/pr/usr/share/icons/Idk2k /home/User/.icons/Idk2k --ro-bind $L/usr/share/fonts /home/User/.local/share/fonts --ro-bind $S/tf/full/usr/share/fontconfig/conf.avail /usr/share/fontconfig/conf.avail --tmpfs /etc/fonts --ro-bind $S/fa/efonts /etc/fonts \
  --tmpfs /usr/local --ro-bind $L/usr/local/lib/paneless /usr/local/lib/paneless --ro-bind $FD/rootfs/usr/local/lib/paneless/futureapps /usr/local/lib/fa \
  --unshare-net --unshare-pid --die-with-parent --clearenv --setenv HOME /home/User --setenv DISPLAY "$(cat $T/display)" --setenv PATH /usr/bin --setenv LANG C.UTF-8 \
  --setenv XDG_RUNTIME_DIR /home/User/run --setenv XDG_CURRENT_DESKTOP XFCE --setenv XDG_SESSION_TYPE x11 --setenv GTK_THEME PANELESS --setenv NO_AT_BRIDGE 1 \
  ${MODS:+--setenv GTK3_MODULES "$MODS"} timeout ${SECS:-25} ${BIN:-/usr/bin/chromium} "$@"
