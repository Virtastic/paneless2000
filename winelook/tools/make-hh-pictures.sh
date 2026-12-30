#!/bin/sh
# make-hh-pictures.sh HELP_DIR OUTDIR: the pictures of the HTML Help window (dlls/hhctrl.ocx) from the ones Windows Help already has
# in the tree (everyday/rootfs/usr/share/paneless/help: hhctrl.ocx' own strips). The order is that of hhctrl.ocx/resource.h.
set -e; H=$1; O=$2
row() { out=$1; suf=$2; dir=$3; shift 3; set -- $(for n; do echo "$dir/$n$suf.png"; done); magick "$@" -background '#ff00ff' -alpha remove -alpha off +append -type TrueColor BMP3:"$O/$out.bmp"; }
T="stop refresh home locate show hide back forward options print"
row hhtoolbar "" "$H/tb" $T; row hhtoolbarhot -hot "$H/tb" $T
row hhtreeview "" "$H/tree" topic book book-open
