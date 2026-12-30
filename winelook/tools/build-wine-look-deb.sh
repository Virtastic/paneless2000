#!/bin/bash
# build-wine-look-deb.sh SRC OUTDIR - package the rebuilt Wine files as wine-paneless-look.
#
# SRC = Ubuntu's wine source with winelook/patches/wine-*-paneless.patch and src/wine/copy-into-tree.sh applied, configured by
# configure-wine-source.sh and built by build-wine-look.sh. Whole recipe: winelook/INTEGRATION.md, "Wine updates".
# The package replaces the files of wine-look-files.txt through dpkg-divert and depends on that exact Wine version, so apt can
# never mix them with another build.
#
# The stock files lie in /usr/lib/paneless/wine/stock, not beside ours: everything in Wine's own folders counts as a module for
# wineboot, and up to the old package's +ment2k1 it registered "comdlg32.dll.ubuntu" for the Open box of newer programs.
#
# Up to release 23 the package was called wine-ment2k-look (stock files in /usr/lib/ment2k/wine/stock, with +ment2k1 beside ours).
# This one conflicts with it and replaces it: "dpkg -i" of this package alone takes the old one off. Our files are in place all the
# time: the stock files get second names first, then the diversions change hands, then dpkg puts the new files over the old ones.
# Tests: qa/round27/compiled/tools/test-wine-look-deb.sh.
set -eu
SRC=$(realpath "$1"); OUT=$2; H=$(dirname "$(realpath "$0")"); . "$H/module-paths.sh"
WINEVER=10.0~repack-12ubuntu1
VER=$WINEVER+paneless3
L=usr/lib/x86_64-linux-gnu/wine
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
mkdir -p "$T/DEBIAN" "$T/usr/share/doc/wine-paneless-look"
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
cat > "$T/usr/share/doc/wine-paneless-look/README" <<TXT
Windows 2000 look for Wine $WINEVER, built from Ubuntu's source with our patch. Wine is free software under the GNU
Lesser General Public License, version 2.1 or later; its source comes from Ubuntu ("apt-get source wine=$WINEVER") and the patch from
whoever gave you this system. The stock files are kept in /usr/lib/paneless/wine/stock and come back when this package is removed.
TXT
cat > "$T/DEBIAN/control" <<TXT
Package: wine-paneless-look
Version: $VER
Architecture: amd64
Maintainer: Windows 2000 <root@localhost>
Depends: libwine (= $WINEVER), wine64 (= $WINEVER)
Conflicts: wine-ment2k-look
Replaces: wine-ment2k-look
Provides: wine-ment2k-look
Section: otherosfs
Priority: optional
Installed-Size: $(du -sk "$T/usr" | cut -f1)
Description: Windows 2000 look for Windows programs
 Rebuilt files of Ubuntu's Wine with the windows, texts, pictures and
 behaviour of Windows 2000.
TXT
# ---- maintainer scripts: one table, one set of functions ----
{
    echo 'P=wine-paneless-look; L=/usr/lib/x86_64-linux-gnu/wine; K=/usr/lib/paneless/wine/stock'
    echo "FILES=\"$FILES\""
    cat <<'TXT'
O=wine-ment2k-look; OK=/usr/lib/ment2k/wine/stock; KEEP=/usr/lib/paneless/wine/stock.keep; INFO=/var/lib/dpkg/info/$O.postrm
# a second name for a file; only a whole file ever has the new name
also() {
    mkdir -p "${2%/*}"; rm -f "$2.part"
    [ ! "$1" -ef "$2" ] || return 0             # from a cut-off run; mv would refuse
    ln "$1" "$2.part" 2>/dev/null || cp -p "$1" "$2.part"
    mv -f "$2.part" "$2"
}
divert() { dpkg-divert --quiet --no-rename --package "$1" --divert "$2" "$3" "$4"; }
# from the old package, whose stock file lies at $1. dpkg takes the old package for one whose files are diverted now and deletes
# $K/$f with it: the names in $KEEP outlive that, postinst puts them back
take() {
    if [ -e "$1" ]; then also "$1" $KEEP/$f; also "$1" $K/$f; fi
    divert $O "$1" --remove $L/$f
    divert $P $K/$f --add $L/$f
    rm -f "$1"
}
# put the stock files aside; from any earlier state, also a half finished one
aside() {
    for f in $FILES; do
        case $(dpkg-divert --truename $L/$f) in
            $K/$f) ;;
            $OK/$f) take $OK/$f ;;
            $L/$f.ubuntu) take $L/$f.ubuntu ;;                          # as +ment2k1 kept them
            *)  [ -e $K/$f ] || [ ! -e $L/$f ] || also $L/$f $K/$f      # there already: cut off between the two diversions
                divert $P $K/$f --add $L/$f ;;
        esac
        [ ! -e $K/$f ] || rm -f $OK/$f $L/$f.ubuntu $K/$f.part          # left by a cut-off run
    done
    # the last script of +ment2k1 stops at diversions that are not its own any more; there is nothing left for it to do
    if [ -e $INFO ] && grep -q 'ubuntu /usr' $INFO && ! grep -q '^aside()' $INFO; then
        mkdir -p $KEEP; also $INFO $KEEP/postrm; rm -f $INFO; printf '#!/bin/sh\nexit 0\n' > $INFO; chmod 755 $INFO
    fi
}
kept() {
    [ -d $KEEP ] || return 0
    for f in $FILES; do [ ! -e $KEEP/$f ] || [ -e $K/$f ] || also $KEEP/$f $K/$f; done
    rm -rf /usr/lib/paneless/wine/stock.keep
}
# the stock files take their places again
back() {
    kept
    for f in $FILES; do
        [ "$(dpkg-divert --truename $L/$f)" = $K/$f ] || continue
        rm -f $K/$f.part
        if [ $K/$f -ef $L/$f ]; then rm -f $K/$f; elif [ -e $K/$f ]; then mv -f $K/$f $L/$f; fi
        divert $P $K/$f --remove $L/$f
    done
    rmdir $K/x86_64-unix $K/x86_64-windows $K/i386-windows $K 2>/dev/null || true
}
# installing did not work out: the old package stays and gets its diversions back
giveback() {
    if [ -d $KEEP ]; then
        for f in $FILES; do
            [ -e $KEEP/$f ] && [ "$(dpkg-divert --truename $L/$f)" = $K/$f ] || continue
            if [ -e $KEEP/postrm ]; then to=$L/$f.ubuntu; else to=$OK/$f; fi
            also $KEEP/$f $to; rm -f $K/$f
            divert $P $K/$f --remove $L/$f
            divert $O $to --add $L/$f
        done
        [ ! -e $KEEP/postrm ] || also $KEEP/postrm $INFO
        rm -rf /usr/lib/paneless/wine/stock.keep
    fi
    back
}
TXT
} > "$T/common"
script() { { echo '#!/bin/sh'; echo 'set -e'; cat "$T/common"; cat; } > "$T/DEBIAN/$1"; chmod 755 "$T/DEBIAN/$1"; }
script preinst <<'TXT'
case $1 in install|upgrade) aside ;; esac
TXT
script postinst <<'TXT'
case $1 in configure) kept ;; esac
TXT
script postrm <<'TXT'
case $1 in
    remove|disappear) back ;;
    abort-install) giveback ;;
esac
TXT
rm "$T/common"
(cd "$T"; find usr -type f -print0 | sort -z | xargs -0 md5sum > DEBIAN/md5sums)
mkdir -p "$OUT"
dpkg-deb --root-owner-group -Zxz --build "$T" "$OUT/wine-paneless-look_${VER}_amd64.deb"
