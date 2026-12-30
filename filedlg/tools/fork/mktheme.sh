#!/bin/bash
# Build a test copy of the build-tree PANELESS theme (theme-fixes' patched copy) with the
# filedlg tooltip CSS imported last, at $S/fdt-theme/themes.  Use:
#   EXTRA_BINDS="--ro-bind $S/fdt-theme/themes /usr/share/themes" NAME=balloon tools/run.sh start
S=/tmp/paneless-scratch
FD="$(cd "$(dirname "$0")/../.." && pwd)"
O=$S/fdt-theme/themes
rm -rf $S/fdt-theme; mkdir -p $O
cp -a $S/tf/root/usr/share/themes/. $O/
for v in gtk-3.0 gtk-4.0; do
  cp $FD/rootfs/usr/share/themes/PANELESS/$v/paneless-tooltips.css $O/PANELESS/$v/
  grep -q paneless-tooltips.css $O/PANELESS/$v/gtk.css || printf '\n/* PANELESS filedlg: Win2K tooltips, must stay last */\n@import url("paneless-tooltips.css");\n' >> $O/PANELESS/$v/gtk.css
done
echo $O
