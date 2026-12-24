#!/bin/bash
# dragicons: Ubuntu 26.04's xfdesktop4 4.20.1-1ubuntu2 with one patch (3001: icons are dragged and dropped as in Windows 2000), as
# xfdesktop4 4.20.1-1ubuntu2+ment2k1 (sorts below a security update 4.20.1-1ubuntu2.1, see updatesafe/).
#     bash dragicons/xfdesktop/build-xfdesktop.sh [OUTDIR]        in the build root: SKIP_APT=1 FAKEROOT=1 WORK=dir (as for the panel)
# Build packages: the .dsc's Build-Depends. The source is Ubuntu's (source/SHA256SUMS).
set -euo pipefail
H="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; OUT="$(mkdir -p "${1:-$H/debs}" && cd "${1:-$H/debs}" && pwd)"
WORK=${WORK:-/tmp/ment2k-xfdesktop-build}; VER=4.20.1-1ubuntu2; NEWVER=$VER+ment2k1
(cd "$H/source" && sha256sum -c --quiet SHA256SUMS)
rm -rf "${WORK:?}"; mkdir -p "$WORK"; cd "$WORK"
cp "$H"/source/xfdesktop4_* .
dpkg-source --no-check -x "xfdesktop4_$VER.dsc" src >/dev/null; cd src
mkdir -p debian/patches; cp "$H"/3001_*.patch debian/patches/; (cd debian/patches && ls 3001_*.patch) >> debian/patches/series
{ printf 'xfdesktop4 (%s) resolute; urgency=medium\n\n  * Icons stay where they are dropped, drag picture with names, no grid outline.\n\n' "$NEWVER"
  printf ' -- MENT2K build <root@localhost>  Wed, 23 Dec 2026 00:00:00 +0000\n\n'; cat debian/changelog; } > debian/changelog.new
mv debian/changelog.new debian/changelog
export DEB_BUILD_OPTIONS="nocheck nodoc parallel=$(nproc)" SOURCE_DATE_EPOCH=1766448000
dpkg-buildpackage -b -uc -us ${FAKEROOT:+-rfakeroot} ${SKIP_APT:+-d} > "$WORK/build.log" 2>&1 || { grep -n "error\|FAILED" "$WORK/build.log" | grep -v gcc | head -30; exit 1; }
cd ..; rm -f "$OUT"/*.deb; ls *.deb; cp xfdesktop4_"$NEWVER"_*.deb "$OUT"/; for f in xfdesktop4-data_"$NEWVER"_*.deb; do [ -e "$f" ] && cp "$f" "$OUT"/; done; ls -l "$OUT"
