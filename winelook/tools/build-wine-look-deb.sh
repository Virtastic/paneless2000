#!/bin/bash
# build-wine-look-deb.sh SRC OUTDIR - package the rebuilt Wine files as wine-ment2k-look.
#
# SRC = Ubuntu's wine source with winelook/patches/wine-*-ment2k.patch and src/wine/copy-into-tree.sh applied, configured by
# configure-wine-source.sh and built by build-wine-look.sh. Whole recipe: winelook/INTEGRATION.md, "Wine updates".
# The package replaces the files of wine-look-files.txt through dpkg-divert and depends on that exact Wine version, so apt can
# never mix them with another build.
#
# The stock files lie in /usr/lib/ment2k/wine/stock, not beside ours: everything in Wine's own folders counts as a module for
# wineboot, and up to +ment2k1 it registered "comdlg32.dll.ubuntu" for the Open box of newer programs.
set -eu
SRC=$(realpath "$1"); OUT=$2; H=$(dirname "$(realpath "$0")"); . "$H/module-paths.sh"
WINEVER=10.0~repack-12ubuntu1
VER=$WINEVER+ment2k2
L=usr/lib/x86_64-linux-gnu/wine
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
mkdir -p "$T/DEBIAN" "$T/usr/share/doc/wine-ment2k-look"
FILES=
while read -r m; do
    p=$(paths "$m")
    while IFS=$'\t' read -r f b; do
        FILES="$FILES $f"
        install -D -m 644 "$SRC/$b" "$T/$L/$f"
        case $f in
            wineserver) chmod 755 "$T/$L/$f"; strip --remove-section=.comment --remove-section=.note "$T/$L/$f" ;;
            *.so) strip --remove-section=.comment --remove-section=.note --strip-unneeded "$T/$L/$f" ;;
            # stripping loses the mark that tells Wine its own modules from real ones: winebuild puts it back
            x86_64-windows/*) x86_64-w64-mingw32-strip --strip-debug "$T/$L/$f"; "$SRC/tools/winebuild/winebuild" --builtin "$T/$L/$f" ;;
            i386-windows/*) i686-w64-mingw32-strip --strip-debug "$T/$L/$f"; "$SRC/tools/winebuild/winebuild" --builtin "$T/$L/$f" ;;
        esac
        case $f in *-windows/*) [ "$(dd if="$T/$L/$f" bs=1 skip=64 count=16 2>/dev/null)" = "Wine builtin DLL" ] || { echo "!! $f lost its mark" >&2; exit 1; } ;; esac
    done <<< "$p"
done < <(grep -v '^#' "$H/wine-look-files.txt")
FILES=${FILES# }
# without libsdl2-dev the build runs through, but game controllers get the wrong buttons
[ "$(grep -ao 'SDL_[A-Za-z]*' "$T/$L/x86_64-unix/winebus.so" | sort -u | wc -l)" -gt 30 ] || { echo "!! winebus.so was built without SDL (libsdl2-dev)" >&2; exit 1; }
cat > "$T/usr/share/doc/wine-ment2k-look/README" <<TXT
Windows 2000 look for Wine $WINEVER, built from Ubuntu's source with our patch. Wine is free software under the GNU
Lesser General Public License, version 2.1 or later; its source comes from Ubuntu ("apt-get source wine=$WINEVER") and the patch from
whoever gave you this system. The stock files are kept in /usr/lib/ment2k/wine/stock and come back when this package is removed.
TXT
cat > "$T/DEBIAN/control" <<TXT
Package: wine-ment2k-look
Version: $VER
Architecture: amd64
Maintainer: Windows 2000 <root@localhost>
Depends: libwine (= $WINEVER), wine64 (= $WINEVER)
Section: otherosfs
Priority: optional
Installed-Size: $(du -sk "$T/usr" | cut -f1)
Description: Windows 2000 look for Windows programs
 Rebuilt files of Ubuntu's Wine with the windows, texts, pictures and
 behaviour of Windows 2000.
TXT
# ---- maintainer scripts: one table, one set of functions ----
{
    echo 'P=wine-ment2k-look; L=/usr/lib/x86_64-linux-gnu/wine; K=/usr/lib/ment2k/wine/stock'
    echo "FILES=\"$FILES\""
    echo 'FIRST="x86_64-unix/win32u.so x86_64-unix/winex11.so"'
    echo 'for a in x86_64 i386; do for m in user32.dll comdlg32.dll shell32.dll winecfg.exe; do FIRST="$FIRST $a-windows/$m"; done; done'
    cat <<'TXT'
# put the stock files aside; from any earlier state, also a half finished one
aside() {
    mkdir -p $K/x86_64-unix $K/x86_64-windows $K/i386-windows
    for f in $FILES; do
        case $(dpkg-divert --truename $L/$f) in
            $K/$f) ;;
            $L/$f.ubuntu)                       # as +ment2k1 kept them
                dpkg-divert --quiet --package $P --no-rename --divert $L/$f.ubuntu --remove $L/$f
                [ ! -e $L/$f.ubuntu ] || mv -f $L/$f.ubuntu $K/$f
                dpkg-divert --quiet --package $P --no-rename --divert $K/$f --add $L/$f ;;
            *)  if [ -e $K/$f ]; then           # cut off between "mv" and "--add"
                    dpkg-divert --quiet --package $P --no-rename --divert $K/$f --add $L/$f
                else
                    dpkg-divert --quiet --package $P --rename --divert $K/$f --add $L/$f
                fi ;;
        esac
    done
}
# the stock files take their places again
back() {
    for f in $FILES; do
        [ "$(dpkg-divert --truename $L/$f)" = $K/$f ] || continue
        dpkg-divert --quiet --package $P --rename --divert $K/$f --remove $L/$f
    done
    rmdir $K/x86_64-unix $K/x86_64-windows $K/i386-windows $K 2>/dev/null || true
}
TXT
} > "$T/common"
script() { { echo '#!/bin/sh'; echo 'set -e'; cat "$T/common"; cat; } > "$T/DEBIAN/$1"; chmod 755 "$T/DEBIAN/$1"; }
script preinst <<'TXT'
case $1 in install|upgrade) aside ;; esac
TXT
script prerm <<'TXT'
# dpkg cannot go back to +ment2k1 in one step: it would delete the stock files that take their places again. Remove first, then install.
if [ "$1" = upgrade ] && dpkg --compare-versions "$2" lt 10.0~repack-12ubuntu1+ment2k2; then
    echo "Remove $P first, then install version $2." >&2
    exit 1
fi
TXT
script postrm <<'TXT'
case $1 in
    remove|disappear) back ;;
    abort-install) back ;;
    abort-upgrade)                              # +ment2k1 stays: its own files are where it put them, the others get the stock ones back
        if dpkg --compare-versions "$2" lt 10.0~repack-12ubuntu1+ment2k2; then
            for f in $FIRST; do
                [ "$(dpkg-divert --truename $L/$f)" = $K/$f ] || continue
                dpkg-divert --quiet --package $P --no-rename --divert $K/$f --remove $L/$f
                [ ! -e $K/$f ] || mv -f $K/$f $L/$f.ubuntu
                dpkg-divert --quiet --package $P --no-rename --divert $L/$f.ubuntu --add $L/$f
            done
            back
        fi ;;
esac
TXT
rm "$T/common"
(cd "$T"; find usr -type f -print0 | sort -z | xargs -0 md5sum > DEBIAN/md5sums)
mkdir -p "$OUT"
dpkg-deb --root-owner-group -Zxz --build "$T" "$OUT/wine-ment2k-look_${VER}_amd64.deb"
