#!/bin/sh
# copy-into-tree.sh WINE_SRC - our pictures and icons for Ubuntu's Wine 10.0 source (diff cannot carry them).
# Run after winelook/patches/wine-10.0~repack-12ubuntu1-paneless.patch. tree/ has the source's own folders: dlls/..., programs/...
# Where Wine keeps a picture as .svg, an .ico or .bmp of the same name beside it is taken instead (tools/makedep.c).
set -e
D=$(dirname "$0"); T=$1
[ -f "$T/dlls/user32/user32.rc" ] || { echo "usage: $0 WINE_SRC" >&2; exit 2; }
cp -r "$D/tree/." "$T/"
