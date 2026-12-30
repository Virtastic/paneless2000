#!/bin/bash
# Compose the PANELESS layer as chroot-setup.sh installs it (same order, no apt), for the perf harness.
# usage: mklayer.sh OUT [TREE]     TREE = build tree to read (default: this one; use a patched copy for "after")
set -e
S=/tmp/paneless-scratch
SELF="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
OUT=$1; P=${2:-$SELF}
rm -rf "$OUT"; mkdir -p "$OUT"
put() { [ -d "$P/$1" ] && cp -a "$P/$1/." "$OUT/"; }
for d in rootfs screensavers/rootfs apps2/rootfs systools/rootfs cmd/rootfs admintools/rootfs network/rootfs \
  everyday/rootfs accessories/rootfs startmenu/rootfs security/rootfs fonts/rootfs theme-fixes/rootfs helpbtn/rootfs \
  whatsthis/rootfs logon-browser/greeter/rootfs sounds/rootfs pixelbook/rootfs apps/rootfs installer/rootfs cpl2/rootfs; do put $d; done
# branding: .desktop files no-clobber, rest over
mkdir -p "$OUT/usr/local/share/applications"
cp -an "$P/branding/rootfs/usr/local/share/applications/." "$OUT/usr/local/share/applications/"
tar -C "$P/branding/rootfs" --exclude=./usr/local/share/applications -cf - . | tar -C "$OUT" -xf -
for d in explorer/rootfs shell2/rootfs combos/rootfs deskmenu/rootfs filedlg/rootfs; do put $d; done
[ -n "$ALL" ] && for d in hidpi2/rootfs iefonts/rootfs evepower/rootfs winelook/rootfs office/rootfs office-excel/rootfs office-ppt/rootfs office-word/rootfs linuxapps/rootfs pkginstall/rootfs wine/rootfs keys/rootfs popups/rootfs winupdate/rootfs claudewin/rootfs updatesafe/rootfs; do put $d || true; done
# theme: composed by combos/tools/mktheme.sh, then the same two post-passes chroot-setup.sh runs
bash "$SELF/combos/tools/mktheme.sh" "$OUT/usr/share/themes.new" >/dev/null
rm -rf "$OUT/usr/share/themes"; mv "$OUT/usr/share/themes.new" "$OUT/usr/share/themes"
python3 "$P/theme-fixes/gtk3-css-clean.py" "$OUT/usr/share/themes/PANELESS/gtk-3.0" >/dev/null || echo "css-clean failed"
rm -rf "$OUT/usr/share/icons/Win2K"; mkdir -p "$OUT/usr/share/icons"; cp -a "$P/icons/theme/Win2K" "$OUT/usr/share/icons/Win2K"
gtk-update-icon-cache -f -t -q "$OUT/usr/share/icons/Win2K" 2>/dev/null || true
ln -sfn /home "$OUT/Documents and Settings"; ln -sfn /opt "$OUT/Program Files"; ln -sfn /usr/share/paneless/drive-c/WINNT "$OUT/WINNT"
rm -rf "$OUT/usr/share/glib-2.0/schemas"   # harness binds the compiled set
rm -f "$OUT/etc/passwd" "$OUT/etc/group"
# bytecode exactly where chroot-setup.sh compiles it (stamp = file mtime, so valid in the sandbox)
FULL=$S/tf/full
bwrap --ro-bind $FULL / --dev /dev --proc /proc --bind "$OUT" /mnt --ro-bind "$P" /srv bash -c '
  cd /mnt; for d in $(grep -oE "compileall -q [^ ]+" /srv/chroot-setup.sh | sed "s/compileall -q //"); do
    [ -d /mnt$d ] && python3 -m compileall -q -s /mnt -p / /mnt$d; done; true'
[ -f "$P/perf-post.sh" ] && ( cd "$OUT"; bash "$P/perf-post.sh" "$OUT" "$FULL" ) || true
du -sh "$OUT" | cut -f1
