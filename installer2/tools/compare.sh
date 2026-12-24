#!/bin/bash
# compare.sh OUT.png BEFORE.png AFTER.png [crop WxH+X+Y]  : labeled side-by-side (before | after)
out=$1; b=$2; a=$3; c=${4:-966x690+157+55}
lab() { magick "$1" -crop "$c" +repage -background '#202020' -fill white -font DejaVu-Sans -pointsize 16 label:"$2" -gravity center -append "$3"; }
t=$(mktemp -d); lab "$b" "BEFORE (current ISO, qa/install)" $t/b.png; lab "$a" "AFTER (installer2 patches, own VM)" $t/a.png
magick $t/b.png $t/a.png -bordercolor '#202020' -border 4 +append "$out"; rm -rf $t; echo "$out"
