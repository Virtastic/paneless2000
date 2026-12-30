#!/bin/bash
# popups harness layers. img/paneless = the image's own minimal.standard.paneless layer (unsquashfs of the built ISO, read-only
# use); cur = what the build tree has changed since (same order as chroot-setup.sh); new = popups/rootfs + patched files.
# usage: tools/mklayer.sh      (nothing outside $K is written)
S=/tmp/paneless-scratch; K=$S/popups
FD="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; P="$(dirname "$FD")"
rm -rf "$K/cur" "$K/new"; mkdir -p "$K/cur" "$K/new"
for d in rootfs network/rootfs everyday/rootfs startmenu/rootfs security/rootfs theme-fixes/rootfs helpbtn/rootfs sounds/rootfs \
         pixelbook/rootfs apps/rootfs cpl2/rootfs explorer/rootfs shell2/rootfs combos/rootfs deskmenu/rootfs filedlg/rootfs keys/rootfs; do
  [ -d "$P/$d" ] && cp -a --reflink=auto "$P/$d/." "$K/cur/"
done
rm -rf "$K/cur/usr/share/themes" "$K/cur/usr/share/glib-2.0"          # the image layer has these composed and compiled
# chroot-setup.sh compiles the GTK modules from source, the prebuilt .so in the tree can be older: keep the image's
(cd "$K/cur" && find . -name '*.so' | while read -r f; do [ -f "$K/img/paneless/$f" ] && rm "$f"; done)
# an installed system has the en_US locale compiled; programs with file capabilities (gnome-keyring-daemon) ignore LOCPATH
mkdir -p "$K/cur/usr/lib/locale" && cp -a "$K/loc/en_US.UTF-8" "$K/cur/usr/lib/locale/en_US.utf8"
cp -a "$FD/rootfs/." "$K/new/" 2>/dev/null
[ -d "$FD/work/patched" ] && cp -a "$FD/work/patched/." "$K/new/"     # result of patches/*.patch, installed paths
m=usr/local/lib/paneless/theme-fixes; [ -f "$K/new/$m/paneless-msgbox-module.c" ] && gcc -shared -fPIC -O2 -o "$K/new/$m/libpaneless-msgbox.so" "$K/new/$m/paneless-msgbox-module.c"   # as chroot-setup.sh does
# paneless-tray belongs to tray/: its working copy when there is one (it starts our traywatch.py), else the one with our own hook
if [ -f "$P/tray/work/b/everyday/rootfs/usr/local/bin/paneless-tray" ] && [ -z "$TRAYOLD" ]; then
  for d in "$P/tray/work/b/everyday/rootfs" "$P/tray/rootfs"; do cp -a "$d/." "$K/new/"; done
else mkdir -p "$K/new/usr/local/bin"; cp -a "$FD/work/tray-fallback" "$K/new/usr/local/bin/paneless-tray"; fi
echo "cur $(du -sh "$K/cur" | cut -f1)  new $(du -sh "$K/new" | cut -f1)"
