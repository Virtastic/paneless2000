#!/bin/bash
# render whitelabel.yaml + slides with the edited generator (work/b) into work/out
cd "$(dirname "${BASH_SOURCE[0]}")/../work" || exit 1
T=$(mktemp -d); trap 'rm -rf "$T" root' EXIT
mkdir -p root/installer/screenshots; for d in rootfs tools; do ln -sfn ../../b/installer/$d root/installer/$d; done
ln -sfn ../../../../installer/sources root/installer/sources; ln -sfn ../../../icons root/icons
F=$(find ../../fonts /usr/share/wine/fonts -iname tahoma.ttf 2>/dev/null | head -1)
printf '<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd"><fontconfig><include>/etc/fonts/fonts.conf</include><dir>%s</dir><cachedir>%s</cachedir></fontconfig>' "$(dirname "$(readlink -f "$F")")" "$T" > "$T/fonts.conf"
FONTCONFIG_FILE="$T/fonts.conf" fc-match Tahoma
FONTCONFIG_FILE="$T/fonts.conf" python3 root/installer/tools/render_provision.py root out
