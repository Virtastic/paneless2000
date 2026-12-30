#!/bin/bash
# compare.sh OURS REF OUT "caption" [ref-scale%] : ours | real Win2K, same height scale, labelled.
O=$1; R=$2; OUT=$3; CAP=$4; RS=${5:-100}
F=$(fc-list | grep -i 'DejaVuSans.ttf' | head -1 | cut -d: -f1)
TMP=$(mktemp -d)
magick "$R" -filter point -resize ${RS}% "$TMP/r.png"
for x in o r; do
  src=$O; [ $x = r ] && src=$TMP/r.png
  lab="PANELESS (ours)"; [ $x = r ] && lab="Windows 2000 ($(basename "$R"))"
  magick "$src" -background white -gravity north -splice 0x20 -font "$F" -pointsize 12 -annotate +0+3 "$lab" "$TMP/$x.png"
done
magick "$TMP/o.png" "$TMP/r.png" -background white -gravity north +smush 12 -gravity south -splice 0x18 -font "$F" -pointsize 11 -annotate +0+2 "$CAP" "$OUT"
rm -rf "$TMP"
