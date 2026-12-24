#!/bin/bash
# mkmerged.sh OUTDIR: stack every workstream's rootfs/ in the order chroot-setup.sh copies them (no wine/office/games), so the
# harness runs our programs next to the neighbours' files of the real build. Read-only for the tree.
set -e
A="$(cd "$(dirname "$0")/.." && pwd)"; P="$(dirname "$A")"; O=${1:?out}
rm -rf "$O"; mkdir -p "$O"
grep -oE '"\$S/[a-z0-9/-]*rootfs/\."' $P/chroot-setup.sh | sed 's/"\$S\///;s/\/\."//' | while read -r d; do
  case "$d" in wine/*|office*|games*) continue;; pixelbook-rootfs) d=pixelbook/rootfs;; evepower-rootfs) d=evepower/rootfs;; esac
  [ -d "$P/$d" ] && { cp -a --remove-destination "$P/$d/." "$O/" 2>/dev/null || cp -a "$P/$d/." "$O/" || echo "!! $d"; }
done
mkdir -p "$O/usr/share/icons/Win2K"; cp -a "$P/icons/theme/Win2K/." "$O/usr/share/icons/Win2K/"
