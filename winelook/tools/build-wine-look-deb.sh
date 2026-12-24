#!/bin/bash
# build-wine-look-deb.sh SRC OUTDIR - package the rebuilt Wine files as wine-ment2k-look.
#
# SRC is the Ubuntu wine 10.0~repack-12ubuntu1 source tree with debian/patches applied, then
# winelook/patches/wine-10.0~repack-12ubuntu1-ment2k.patch and winelook/src/wine/ copied in,
# configured like debian/rules and built with:
#   make dlls/win32u/all dlls/winex11.drv/all dlls/user32/all dlls/comdlg32/all \
#        dlls/shell32/all programs/winecfg/all
# The package replaces 10 files of libwine through dpkg-divert and depends on that exact
# libwine version, so apt can never mix them with another Wine build (see INTEGRATION.md).
set -eu
SRC=$1; OUT=$2
WINEVER=10.0~repack-12ubuntu1
VER=$WINEVER+ment2k1
L=usr/lib/x86_64-linux-gnu/wine
FILES="x86_64-unix/win32u.so x86_64-unix/winex11.so
x86_64-windows/user32.dll x86_64-windows/comdlg32.dll x86_64-windows/shell32.dll x86_64-windows/winecfg.exe
i386-windows/user32.dll i386-windows/comdlg32.dll i386-windows/shell32.dll i386-windows/winecfg.exe"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
mkdir -p $T/DEBIAN $T/$L/x86_64-unix $T/$L/x86_64-windows $T/$L/i386-windows $T/usr/share/doc/wine-ment2k-look
src_of() {
    case $1 in
        x86_64-unix/win32u.so) echo dlls/win32u/win32u.so ;;
        x86_64-unix/winex11.so) echo dlls/winex11.drv/winex11.so ;;
        */winecfg.exe) echo programs/winecfg/${1%%/*}/winecfg.exe ;;
        *) b=${1#*/}; echo dlls/${b%.dll}/${1%%/*}/$b ;;
    esac
}
for f in $FILES; do
    install -m 644 "$SRC/$(src_of $f)" "$T/$L/$f"
done
strip --remove-section=.comment --remove-section=.note --strip-unneeded $T/$L/x86_64-unix/*.so
cat > $T/usr/share/doc/wine-ment2k-look/README <<'TXT'
MENT2K: Windows 2000 look for Wine 10.0 (Ubuntu 10.0~repack-12ubuntu1), built from Ubuntu's
source with winelook/patches/wine-10.0~repack-12ubuntu1-ment2k.patch. The stock files are
kept as <name>.ubuntu (dpkg-divert) and come back when this package is removed.
TXT
{
    echo "Package: wine-ment2k-look"
    echo "Version: $VER"
    echo "Architecture: amd64"
    echo "Maintainer: MENT2K <root@localhost>"
    echo "Depends: libwine (= $WINEVER)"
    echo "Section: otherosfs"
    echo "Priority: optional"
    echo "Installed-Size: $(du -sk $T/usr | cut -f1)"
    echo "Description: Windows 2000 look for Wine (MENT2K)"
    echo " Rebuilt win32u, winex11, user32, comdlg32, shell32 and winecfg from Ubuntu's Wine"
    echo " source: no Wine icon in dialog captions, Windows 2000 message box icons, the"
    echo " Windows 2000 Open/Save dialog, exact pixel doubling at 2x, the Windows 2000 About"
    echo " box, cascading window placement and the \"?\" caption button."
} > $T/DEBIAN/control
{
    echo '#!/bin/sh'
    echo 'set -e'
    echo 'if [ "$1" = install ] || [ "$1" = upgrade ]; then'
    for f in $FILES; do
        echo "    dpkg-divert --package wine-ment2k-look --add --rename --divert /$L/$f.ubuntu /$L/$f"
    done
    echo 'fi'
} > $T/DEBIAN/preinst
{
    echo '#!/bin/sh'
    echo 'set -e'
    echo 'if [ "$1" = remove ] || [ "$1" = abort-install ] || [ "$1" = disappear ]; then'
    for f in $FILES; do
        echo "    dpkg-divert --package wine-ment2k-look --remove --rename --divert /$L/$f.ubuntu /$L/$f"
    done
    echo 'fi'
} > $T/DEBIAN/postrm
chmod 755 $T/DEBIAN/preinst $T/DEBIAN/postrm
mkdir -p "$OUT"
dpkg-deb --root-owner-group -Zxz --build $T "$OUT/wine-ment2k-look_${VER}_amd64.deb"
