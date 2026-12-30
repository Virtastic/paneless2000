#!/bin/bash
# Paneless 2000, taskbar2: rebuild Ubuntu 26.04's marco 1.26.2-4.1build1 with helpbtn's "?" caption-button
# patch (1001), the Windows 2000 window-menu patch (1002), games2's no-"(as superuser)" caption patch
# (1003), hidpi2's 2x caption-icon patch (1004) and the system menu for taskbar buttons (1005, this folder),
# as .debs versioned 1.26.2-4.1build1+paneless5.
#
# Meant for the build chroot (root, Ubuntu 26.04, apt configured):
#     bash taskbar2/marco/build-marco.sh [OUTDIR]     (OUTDIR default: taskbar2/marco/debs)
# Source and patch 1001 come from ../helpbtn/marco/ (source: (the exact Ubuntu .dsc + tarballs, sha256-checked), so no
# deb-src entry and no network are needed except apt for the build-dependencies. The build-deps
# it installs are purged again afterwards (exactly the packages that were not installed before).
#
# Env: SKIP_APT=1   don't install/purge build-deps (they are already there; used for testing
#                   unprivileged under bwrap, together with FAKEROOT=1 -> dpkg-buildpackage -rfakeroot)
#      WORK=dir     scratch dir (default /tmp/paneless-marco-build, removed at the end)
set -euo pipefail
H="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
HB="$(cd "$H/../../helpbtn" && pwd)"; WP="$(cd "$H/../../wmpolish" && pwd)"; G2="$(cd "$H/../../games2/marco" && pwd)"; HD="$(cd "$H/../../hidpi2/marco" && pwd)"
OUT="$(mkdir -p "${1:-$H/debs}" && cd "${1:-$H/debs}" && pwd)"
WORK=${WORK:-/tmp/paneless-marco-build}
VER=1.26.2-4.1build1
NEWVER=$VER+paneless5
say() { echo "  -- taskbar2/build-marco: $*"; }

(cd "$HB/marco/source" && sha256sum -c --quiet SHA256SUMS)
rm -rf "$WORK"; mkdir -p "$WORK"; trap 'rm -rf "$WORK"' EXIT

NEWPKGS=
if [ -z "${SKIP_APT:-}" ]; then
  export DEBIAN_FRONTEND=noninteractive
  BDEPS=$(sed -n 's/^Build-Depends: //p' "$HB/marco/source/marco_$VER.dsc" | sed 's/([^)]*)//g; s/\[[^]]*\]//g; s/,/ /g')
  dpkg-query -W -f '${Package}\n' | sort > "$WORK/before"
  say "installing build-deps"
  apt-get install -y --no-install-recommends dpkg-dev fakeroot $BDEPS
  dpkg-query -W -f '${Package}\n' | sort > "$WORK/after"
  NEWPKGS=$(comm -13 "$WORK/before" "$WORK/after" | tr '\n' ' ')
fi

say "unpacking marco $VER"
cd "$WORK"
cp "$HB"/marco/source/marco_* .
dpkg-source --no-check -x "marco_$VER.dsc" src >/dev/null
cd src
cp "$HB/marco/1001_paneless-context-help-button.patch" "$WP/marco/1002_paneless-win2k-window-menu.patch" "$G2/1003_paneless-no-owner-title-suffix.patch" "$HD/1004_paneless-hidpi-mini-icon.patch" "$H/1005_paneless-taskbar-system-menu.patch" debian/patches/
printf '%s\n' 1001_paneless-context-help-button.patch 1002_paneless-win2k-window-menu.patch 1003_paneless-no-owner-title-suffix.patch 1004_paneless-hidpi-mini-icon.patch 1005_paneless-taskbar-system-menu.patch >> debian/patches/series
{ printf 'marco (%s) resolute; urgency=medium\n\n' "$NEWVER"
  printf '  * PANELESS: Windows 2000 context help ("?") caption button (appmenu slot,\n'
  printf '    _NET_WM_CONTEXT_HELP / _PANELESS_CONTEXT_HELP).\n'
  printf '  * PANELESS: Windows 2000 system menu (Restore/Move/Size/Minimize/Maximize/\n'
  printf '    Close, Win2K glyphs and metrics; Move/[Size]/Close on dialogs), opened\n'
  printf '    at the caption bottom-left from Alt+Space and the title-bar icon.\n'
  printf '  * PANELESS: no "(as superuser)"/"(as user)"/"(on host)" caption suffixes\n'
  printf '    (Win2K has none; Flatpak sandbox PIDs made every Flatpak "superuser").\n'
  printf '  * PANELESS: at window scale 2 the caption icon is the 16 px mini icon\n'
  printf '    pixel-doubled, not the 32/48 px icon shrunk (Win2K art at 2x).\n'
  printf '  * The system menu for taskbar buttons (_GTK_SHOW_WINDOW_MENU): above the\n'
  printf '    pointer, Restore/Maximize/Close for minimized windows.\n\n'
  printf ' -- PANELESS build <root@localhost>  Tue, 22 Dec 2026 00:00:00 +0000\n\n'
  cat debian/changelog; } > debian/changelog.new
mv debian/changelog.new debian/changelog

say "building (dpkg-buildpackage -b)"
export DEB_BUILD_OPTIONS="nocheck nodoc parallel=$(nproc) ${DEB_BUILD_OPTIONS:-}"
export SOURCE_DATE_EPOCH=1766361600     # reproducible: fixed build date (2026-12-22)
dpkg-buildpackage -b -uc -us ${FAKEROOT:+-rfakeroot} ${SKIP_APT:+-d} > "$WORK/build.log" 2>&1 || { tail -40 "$WORK/build.log"; exit 1; }
cd ..
rm -f "$OUT"/*.deb
cp marco_"$NEWVER"_amd64.deb libmarco-private2_"$NEWVER"_amd64.deb marco-common_"$NEWVER"_all.deb "$OUT"/
ls -l "$OUT"

if [ -n "$NEWPKGS" ]; then
  say "purging build-deps again: $(echo $NEWPKGS | wc -w) packages"
  apt-get purge -y $NEWPKGS >/dev/null
fi
say "done"
