#!/bin/sh
# copy-into-tree.sh WINE_SRC - put MENT2K's binary resources into an Ubuntu wine 10.0 source tree.
# Run after applying winelook/patches/wine-10.0~repack-12ubuntu1-ment2k.patch (the patch refers
# to these files; diff cannot carry them).
set -e
D=$(dirname "$0"); T=$1
[ -f "$T/dlls/user32/user32.rc" ] || { echo "usage: $0 WINE_SRC" >&2; exit 2; }
cp "$D"/user32/oic_*.ico "$T/dlls/user32/resources/"
cp "$D"/comdlg32/ment2k_* "$T/dlls/comdlg32/"
cp "$D"/shell32/ment2k_about_banner*.bmp "$D"/shell32/desktop.ico "$T/dlls/shell32/resources/"
