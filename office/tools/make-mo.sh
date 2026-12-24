#!/bin/sh
# compile office/tools/*-en_US.po into the en_US message catalogs LibreOffice loads
set -e
D=$(dirname "$0")
O="$D/../rootfs/usr/lib/libreoffice/program/resource/en_US/LC_MESSAGES"
mkdir -p "$O"
msgfmt -o "$O/sfx.mo" "$D/sfx-en_US.po"
echo "$O/sfx.mo"
