#!/bin/bash
# Compose the MENT2K theme as chroot-setup.sh installs it (base + theme-fixes + gtk4 + filedlg
# tooltips + combos) into $OUT, for the Xvfb harness. usage: mktheme.sh [OUT] [nocombos]
S=/tmp/ment2k-scratch
P="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
OUT=${1:-$S/combos-t/themes}
rm -rf "$OUT"; mkdir -p "$OUT"
cp -a $S/tf/root/usr/share/themes/. "$OUT/"
T=$OUT/MENT2K
cp -a $P/theme-fixes/rootfs/usr/share/themes/MENT2K/. $T/
rm -rf $T/gtk-4.0; cp -a $P/gtk4/theme/gtk-4.0 $T/gtk-4.0
cp -a $P/filedlg/rootfs/usr/share/themes/MENT2K/. $T/
if [ "$2" != nocombos ]; then
  cp -a $P/combos/rootfs/usr/share/themes/MENT2K/. $T/
  for v in gtk-3.0 gtk-4.0; do
    [ -f $T/$v/ment2k-combos.css ] && printf '\n/* MENT2K combos */\n@import url("ment2k-combos.css");\n' >> $T/$v/gtk.css
  done
fi
for v in gtk-3.0 gtk-4.0; do printf '\n@import url("ment2k-tooltips.css");\n' >> $T/$v/gtk.css; done
echo "$OUT"
