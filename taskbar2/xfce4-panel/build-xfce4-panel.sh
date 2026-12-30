#!/bin/bash
# Paneless 2000, taskbar2: rebuild Ubuntu 26.04's xfce4-panel 4.20.7-1 with six Windows 2000 patches,
# as .debs versioned 4.20.7-1build1+paneless3 (replaces tray's +paneless2):
#   2001  (hidpi2) taskbar button icons at 2x = the 16 px icon pixel-doubled (tasklist plugin)
#   2002  (hidpi2) no "show hidden icons" arrow in the notification area (systray plugin)
#   2003  (tray) notification area: 16 px icons in 18 px cells whatever size they ask for, new icons at the right end
#   2004  (tray) Windows 2000 taskbar menu on every part of the taskbar; clock opens Date/Time on a double click only
#   2005  (tray) Quick Launch, Show Desktop and Start tooltips are one plain line
#   2006  a right click on a taskbar button opens the window's system menu (needs marco +paneless5, taskbar2/marco)
#
# Meant for the build chroot (root, Ubuntu 26.04, apt configured):
#     bash taskbar2/xfce4-panel/build-xfce4-panel.sh [OUTDIR]   (OUTDIR default: taskbar2/xfce4-panel/debs)
# Source comes from hidpi2/xfce4-panel/source/ (the exact Ubuntu .dsc + tarballs, sha256-checked).
# Build-deps it installs are purged again afterwards.
# Env: SKIP_APT=1 (build-deps already there; with FAKEROOT=1 -> dpkg-buildpackage -rfakeroot), WORK=dir
set -euo pipefail
H="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
H2="$(cd "$H/../../hidpi2/xfce4-panel" && pwd)"; TR="$(cd "$H/../../tray/xfce4-panel" && pwd)"
OUT="$(mkdir -p "${1:-$H/debs}" && cd "${1:-$H/debs}" && pwd)"
WORK=${WORK:-/tmp/paneless-xfce4-panel-build}
VER=4.20.7-1
NEWVER=${VER}build1+paneless3   # not "$VER+paneless3": "+" sorts above a security update 4.20.7-1ubuntu0.1 (updatesafe/)
say() { echo "  -- taskbar2/build-xfce4-panel: $*"; }

(cd "$H2/source" && sha256sum -c --quiet SHA256SUMS)
rm -rf "$WORK"; mkdir -p "$WORK"; trap 'rm -rf "$WORK"' EXIT

NEWPKGS=
if [ -z "${SKIP_APT:-}" ]; then
  export DEBIAN_FRONTEND=noninteractive
  BDEPS=$(sed -n '/^Build-Depends:/,/^[A-Z]/p' "$H2/source/xfce4-panel_$VER.dsc" | sed '$d; s/^Build-Depends://' | tr '\n' ' ' \
          | sed 's/([^)]*)//g; s/\[[^]]*\]//g; s/<[^>]*>//g; s/,/ /g')
  dpkg-query -W -f '${Package}\n' | sort > "$WORK/before"
  say "installing build-deps"
  apt-get install -y --no-install-recommends dpkg-dev fakeroot $BDEPS
  dpkg-query -W -f '${Package}\n' | sort > "$WORK/after"
  NEWPKGS=$(comm -13 "$WORK/before" "$WORK/after" | tr '\n' ' ')
fi

say "unpacking xfce4-panel $VER"
cd "$WORK"
cp "$H2"/source/xfce4-panel_* .
dpkg-source --no-check -x "xfce4-panel_$VER.dsc" src >/dev/null
cd src
cp "$H2"/2001_*.patch "$H2"/2002_*.patch "$TR"/2003_*.patch "$TR"/2004_*.patch "$TR"/2005_*.patch "$H"/2006_*.patch debian/patches/
(cd debian/patches && ls 200[1-6]_*.patch) >> debian/patches/series
{ printf 'xfce4-panel (%s) resolute; urgency=medium\n\n' "$NEWVER"
  printf '  * PANELESS: taskbar button icons at window scale 2 are the 16 px icon\n'
  printf '    pixel-doubled (Windows 2000 art at 2x), not the 32 px icon.\n'
  printf '  * PANELESS: no "show hidden icons" arrow in the notification area.\n'
  printf '  * PANELESS: Windows 2000 notification area cells, taskbar menu and clock.\n'
  printf '  * Right click on a taskbar button: the system menu of the window.\n\n'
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
