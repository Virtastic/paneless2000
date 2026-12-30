#!/bin/bash
# PANELESS hidpi2: rebuild Ubuntu 26.04's xfce4-panel 4.20.7-1 with two Windows 2000 patches,
# as .debs versioned 4.20.7-1build1+paneless1:
#   2001  taskbar button icons at 2x = the 16 px icon pixel-doubled (tasklist plugin)
#   2002  no "show hidden icons" arrow in the notification area (systray plugin)
#
# Meant for the build chroot (root, Ubuntu 26.04, apt configured):
#     bash hidpi2/xfce4-panel/build-xfce4-panel.sh [OUTDIR]   (OUTDIR default: hidpi2/xfce4-panel/debs)
# Source comes from hidpi2/xfce4-panel/source/ (the exact Ubuntu .dsc + tarballs, sha256-checked).
# Build-deps it installs are purged again afterwards.
# Env: SKIP_APT=1 (build-deps already there; with FAKEROOT=1 -> dpkg-buildpackage -rfakeroot), WORK=dir
set -euo pipefail
H="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT="$(mkdir -p "${1:-$H/debs}" && cd "${1:-$H/debs}" && pwd)"
WORK=${WORK:-/tmp/paneless-xfce4-panel-build}
VER=4.20.7-1
NEWVER=${VER}build1+paneless1   # "$VER+paneless1" would sort above a security update 4.20.7-1ubuntu0.1
say() { echo "  -- hidpi2/build-xfce4-panel: $*"; }

(cd "$H/source" && sha256sum -c --quiet SHA256SUMS)
rm -rf "$WORK"; mkdir -p "$WORK"; trap 'rm -rf "$WORK"' EXIT

NEWPKGS=
if [ -z "${SKIP_APT:-}" ]; then
  export DEBIAN_FRONTEND=noninteractive
  BDEPS=$(sed -n '/^Build-Depends:/,/^[A-Z]/p' "$H/source/xfce4-panel_$VER.dsc" | sed '$d; s/^Build-Depends://' | tr '\n' ' ' \
          | sed 's/([^)]*)//g; s/\[[^]]*\]//g; s/<[^>]*>//g; s/,/ /g')
  dpkg-query -W -f '${Package}\n' | sort > "$WORK/before"
  say "installing build-deps"
  apt-get install -y --no-install-recommends dpkg-dev fakeroot $BDEPS
  dpkg-query -W -f '${Package}\n' | sort > "$WORK/after"
  NEWPKGS=$(comm -13 "$WORK/before" "$WORK/after" | tr '\n' ' ')
fi

say "unpacking xfce4-panel $VER"
cd "$WORK"
cp "$H"/source/xfce4-panel_* .
dpkg-source --no-check -x "xfce4-panel_$VER.dsc" src >/dev/null
cd src
cp "$H/2001_paneless-tasklist-2x-icons.patch" "$H/2002_paneless-systray-no-arrow.patch" debian/patches/
printf '%s\n' 2001_paneless-tasklist-2x-icons.patch 2002_paneless-systray-no-arrow.patch >> debian/patches/series
{ printf 'xfce4-panel (%s) resolute; urgency=medium\n\n' "$NEWVER"
  printf '  * PANELESS: taskbar button icons at window scale 2 are the 16 px icon\n'
  printf '    pixel-doubled (Windows 2000 art at 2x), not the 32 px icon.\n'
  printf '  * PANELESS: no "show hidden icons" arrow in the notification area.\n\n'
  printf ' -- PANELESS build <root@localhost>  Tue, 22 Dec 2026 00:00:00 +0000\n\n'
  cat debian/changelog; } > debian/changelog.new
mv debian/changelog.new debian/changelog

say "building (dpkg-buildpackage -b)"
export DEB_BUILD_OPTIONS="nocheck nodoc parallel=$(nproc) ${DEB_BUILD_OPTIONS:-}"
export SOURCE_DATE_EPOCH=1766361600
dpkg-buildpackage -b -uc -us ${FAKEROOT:+-rfakeroot} ${SKIP_APT:+-d} > "$WORK/build.log" 2>&1 || { tail -40 "$WORK/build.log"; exit 1; }
cd ..
rm -f "$OUT"/*.deb
cp xfce4-panel_"$NEWVER"_amd64.deb libxfce4panel-2.0-4_"$NEWVER"_amd64.deb "$OUT"/   # the two the image has installed
ls -l "$OUT"

if [ -n "$NEWPKGS" ]; then
  say "purging build-deps again: $(echo $NEWPKGS | wc -w) packages"
  apt-get purge -y $NEWPKGS >/dev/null
fi
say "done"
