#!/bin/bash
# Merge the build tree's rootfs layers in chroot-setup.sh order into a private lower dir for the harness.
# (read-only use of the tree; nothing outside $K is written)
S=/tmp/paneless-scratch; K=$S/sf; L=$K/layer
P="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
rm -rf "$L"; mkdir -p "$L"
for d in rootfs screensavers/rootfs apps2/rootfs systools/rootfs cmd/rootfs admintools/rootfs network/rootfs everyday/rootfs \
         accessories/rootfs startmenu/rootfs security/rootfs fonts/rootfs theme-fixes/rootfs helpbtn/rootfs whatsthis/rootfs \
         sounds/rootfs pixelbook/rootfs apps/rootfs cpl2/rootfs branding/rootfs explorer/rootfs shell2/rootfs combos/rootfs \
         deskmenu/rootfs filedlg/rootfs; do
  [ -d "$P/$d" ] && cp -a --reflink=auto "$P/$d/." "$L/" || echo "missing $d"
done
# patched marco (same debs as the image)
for f in "$P"/hidpi2/marco/debs/*.deb; do dpkg-deb -x "$f" "$L" 2>/dev/null || { t=$(mktemp -d "$K/deb.XXXX"); (cd "$t" && ar x "$f" && tar xf data.tar.*); cp -a "$t"/{usr,etc} "$L"/ 2>/dev/null; rm -rf "$t"; }; done
# themes and icons as used by the other harnesses
mkdir -p "$L/usr/share/themes" "$L/usr/share/icons"
cp -a "$S/combos-t/themes/." "$L/usr/share/themes/"
mkdir -p "$L/usr/share/fonts/truetype"; cp -a "$P"/office/rootfs/usr/share/fonts/truetype/paneless-win2k "$L/usr/share/fonts/truetype/" 2>/dev/null
ln -sfn /usr/share/paneless/drive-c/WINNT "$L/WINNT"; ln -sfn /home "$L/Documents and Settings"; ln -sfn /opt "$L/Program Files"
# commands that need hardware/network or would leave the sandbox
mkdir -p "$L/usr/local/bin"
for f in $S/tf/schemas/org.mate.*.xml; do b=$(basename $f); [ -e $S/tf/full/usr/share/glib-2.0/schemas/$b ] || [ -e $L/usr/share/glib-2.0/schemas/$b ] || cp $f $L/usr/share/glib-2.0/schemas/; done  # mate-desktop-common schemas
echo "layer: $(du -sh "$L" | cut -f1)"
# QA round 4 patches (merged before shellfolders/): apply the ones that touch files this layer holds
for f in "$P"/qa/round4/patches/*.diff; do
  sed -E 's#^(---|\+\+\+) ([ab])/[A-Za-z0-9-]+/rootfs/#\1 \2/#' "$f" | patch -p1 -s -N -d "$L" && echo "applied $(basename "$f")" || echo "FAILED $f"
done
