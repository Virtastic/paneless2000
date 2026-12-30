#!/bin/bash
# sync.sh [a|b]: refresh the test root from the current tree (same order as chroot-setup.sh), unpack the patched
# panel/marco debs; "b" adds this folder's work: tray/work/b (patched files) and tray/rootfs
. "$(dirname "${BASH_SOURCE[0]}")/env.sh"; set -e
for d in rootfs systools/rootfs network/rootfs everyday/rootfs startmenu/rootfs security/rootfs fonts/rootfs theme-fixes/rootfs \
         helpbtn/rootfs hidpi2/rootfs apps/rootfs cpl2/rootfs explorer/rootfs shell2/rootfs combos/rootfs deskmenu/rootfs filedlg/rootfs pkginstall/rootfs keys/rootfs shellfolders/rootfs accessories2/rootfs perf/rootfs; do
  [ -d $P/$d ] && cp -a --no-preserve=ownership $P/$d/. $R/
done
for d in $P/hidpi2/marco/debs/*.deb ${PANELDEBS:-$P/hidpi2/xfce4-panel/debs}/*.deb; do bsdtar -xOf $d 'data.tar*' | bsdtar -x --no-same-owner -f - -C $R; done
if [ "$1" = b ]; then
  cp -a --no-preserve=ownership $P/popups/rootfs/. $R/    # popups/ is not merged yet; its traywatch.py makes the Unplug or Eject icon
  [ -d $P/tray/work/b ] && for d in $P/tray/work/b/*/rootfs; do [ -d $d ] && cp -a --no-preserve=ownership $d/. $R/; done
  cp -a $P/tray/rootfs/. $R/ 2>/dev/null || true
fi
# as chroot-setup does after all theme edits: drop CSS GTK rejects, doubled @2 bitmaps
unshare -r chroot $R /usr/bin/python3 /usr/local/lib/paneless/gtk-theme-add-2x.py /usr/share/themes/PANELESS >/dev/null 2>&1 || echo "add-2x failed"
cp $P/theme-fixes/gtk3-css-clean.py $R/tmp/ && unshare -r chroot $R /usr/bin/python3 /tmp/gtk3-css-clean.py /usr/share/themes/PANELESS/gtk-3.0 >/dev/null 2>&1 || true
unshare -r chroot $R /usr/bin/glib-compile-schemas /usr/share/glib-2.0/schemas 2>/dev/null || true
unshare -r chroot $R gtk-update-icon-cache -f -t -q /usr/share/icons/hicolor || true
unshare -r chroot $R gtk-update-icon-cache -f -t -q /usr/share/icons/Win2K || true
# the build's last step: our programs start through /usr/lib/paneless/pyrun, with cached bytecode
chmod 755 $R/usr/lib/paneless/pyrun; unshare -r chroot $R /usr/bin/python3 -B /usr/local/lib/paneless/perf/finalize.py --no-icons 2>&1 | tail -3
echo "synced $1"
