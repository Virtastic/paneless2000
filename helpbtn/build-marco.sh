#!/bin/bash
# PANELESS helpbtn: rebuild Ubuntu 26.04's marco 1.26.2-4.1build1 with the "?" (context help)
# caption-button patch, as .debs versioned 1.26.2-4.1build1+paneless1.
#
# Meant for the build chroot (root, Ubuntu 26.04, apt configured):
#     bash helpbtn/build-marco.sh [OUTDIR]          (OUTDIR default: helpbtn/debs)
# Source comes from helpbtn/marco/source/ (the exact Ubuntu .dsc + tarballs, sha256-checked), so no
# deb-src entry and no network are needed except apt for the build-dependencies. The build-deps
# it installs are purged again afterwards (exactly the packages that were not installed before).
#
# Env: SKIP_APT=1   don't install/purge build-deps (they are already there; used for testing
#                   unprivileged under bwrap, together with FAKEROOT=1 -> dpkg-buildpackage -rfakeroot)
#      WORK=dir     scratch dir (default /tmp/paneless-marco-build, removed at the end)
set -euo pipefail
H="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT="$(mkdir -p "${1:-$H/debs}" && cd "${1:-$H/debs}" && pwd)"
WORK=${WORK:-/tmp/paneless-marco-build}
VER=1.26.2-4.1build1
NEWVER=$VER+paneless1
say() { echo "  -- helpbtn/build-marco: $*"; }

(cd "$H/marco/source" && sha256sum -c --quiet SHA256SUMS)
rm -rf "$WORK"; mkdir -p "$WORK"; trap 'rm -rf "$WORK"' EXIT

NEWPKGS=
if [ -z "${SKIP_APT:-}" ]; then
  export DEBIAN_FRONTEND=noninteractive
  BDEPS=$(sed -n 's/^Build-Depends: //p' "$H/marco/source/marco_$VER.dsc" | sed 's/([^)]*)//g; s/\[[^]]*\]//g; s/,/ /g')
  dpkg-query -W -f '${Package}\n' | sort > "$WORK/before"
  say "installing build-deps"
  apt-get install -y --no-install-recommends dpkg-dev fakeroot $BDEPS
  dpkg-query -W -f '${Package}\n' | sort > "$WORK/after"
  NEWPKGS=$(comm -13 "$WORK/before" "$WORK/after" | tr '\n' ' ')
fi

say "unpacking marco $VER"
cd "$WORK"
cp "$H"/marco/source/marco_* .
dpkg-source --no-check -x "marco_$VER.dsc" src >/dev/null
cd src
cp "$H/marco/1001_paneless-context-help-button.patch" debian/patches/
echo 1001_paneless-context-help-button.patch >> debian/patches/series
{ printf 'marco (%s) resolute; urgency=medium\n\n' "$NEWVER"
  printf '  * PANELESS: Windows 2000 context help ("?") caption button (appmenu slot,\n'
  printf '    _NET_WM_CONTEXT_HELP / _PANELESS_CONTEXT_HELP).\n\n'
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
