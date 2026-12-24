#!/bin/bash
# compare.sh OUT.png OURS.png "ours caption" REF.png "ref caption" [OURS_ZOOM_CROP REF_ZOOM_CROP]
# side by side (ImageMagick), optional x3 nearest-neighbour zoom row of the two popups (crop geometry WxH+X+Y)
set -e
OUT=$1; O=$2; OC=$3; RF=$4; RC=$5; OZ=$6; RZ=$7
TMP=$(mktemp -d)
BG='#3a6ea5'
lab() { magick -background "$BG" -fill white -font DejaVu-Sans -pointsize 13 label:"$1" "$2"; }
lab "$OC" $TMP/l1.png; lab "$RC" $TMP/l2.png
magick "$O" +repage $TMP/o.png; magick "$RF[0]" +repage $TMP/r.png
magick $TMP/l1.png $TMP/o.png -background "$BG" -append $TMP/c1.png
magick $TMP/l2.png $TMP/r.png -background "$BG" -append $TMP/c2.png
magick $TMP/c1.png $TMP/c2.png -background "$BG" -gravity west -splice 12x0 -gravity north +append $TMP/top.png
if [ -n "$OZ" ]; then
  lab "popups x3 (nearest neighbour): ours | real" $TMP/l3.png
  magick $TMP/o.png -crop "$OZ" +repage -filter point -resize 300% $TMP/z1.png
  magick $TMP/r.png -crop "$RZ" +repage -filter point -resize 300% $TMP/z2.png
  magick $TMP/z1.png $TMP/z2.png -background "$BG" -gravity west -splice 12x0 -gravity north +append $TMP/z.png
  magick $TMP/top.png $TMP/l3.png $TMP/z.png -background "$BG" -gravity northwest -append $TMP/top.png
fi
magick $TMP/top.png -bordercolor "$BG" -border 10 "$OUT"
rm -r "$TMP"
