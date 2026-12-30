#!/bin/bash
# Build combos/screenshots/compare-*.png (before | ours | real Win2K) from shoot.sh/shoot4.sh output.
# usage: compare.sh SHOTDIR
V=${1:-/tmp/paneless-scratch/combos-t/v4}
P="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; O=$P/screenshots; R=$P/refs; mkdir -p $O
lab() { # in label out
  magick "$1" -background '#ffffff' -fill black -font Adwaita-Sans -pointsize 13 label:"$2" +swap -gravity center -append -bordercolor '#ffffff' -border 6 "$3"; }
row() { # out in...
  local o=$1; shift; magick "$@" -background '#ffffff' -gravity north +append "$o"; }
T=$(mktemp -d)
# window crop: 1x window at +87+87 (426x290), 2x at +174+174
# trim the black Xvfb root around the window (+ any popup), keep a desktop-coloured margin
w1() { magick "$1" -bordercolor black -border 1 -trim +repage -bordercolor '#3a6ea5' -border 8 "$2"; }
w2() { magick "$1" -bordercolor black -border 1 -trim +repage -bordercolor '#3a6ea5' -border 16 "$2"; }
for s in 1 2; do
  for i in -1 0 1 2; do w$s $V/o-$s-$i.png $T/o$s$i.png; w$s $V/n-$s-$i.png $T/n$s$i.png; w$s $V/g-$s-$i.png $T/g$s$i.png; done
done
magick $R/winhistory-shutdown-dropdown-open.png $T/r_open1.png
magick $R/winhistory-shutdown-dropdown-open.png -filter point -resize 200% $T/r_open2.png
magick $R/gbg-appearance-combos-closed.png -crop 404x150+0+262 +repage $T/r_closed1.png
magick $T/r_closed1.png -filter point -resize 200% $T/r_closed2.png
for s in 1 2; do
  lab $T/o${s}0.png "before (GTK3 menu mode) ${s}x" $T/a.png
  lab $T/n${s}0.png "ours (GTK3 list mode + module) ${s}x" $T/b.png
  lab $T/r_open$s.png "real Win2K (winhistory.de, Shut Down)" $T/c.png
  row $O/compare-open-shutdown-${s}x.png $T/a.png $T/b.png $T/c.png
  lab $T/o${s}-1.png "before ${s}x" $T/a.png
  lab $T/n${s}-1.png "ours ${s}x (focused field highlighted)" $T/b.png
  lab $T/r_closed$s.png "real Win2K (guidebookgallery, Appearance)" $T/c.png
  row $O/compare-closed-${s}x.png $T/a.png $T/b.png $T/c.png
  lab $T/o${s}1.png "before: entry combo ${s}x" $T/a.png
  lab $T/n${s}1.png "ours: entry combo ${s}x" $T/b.png
  lab $T/r_closed$s.png "real Win2K" $T/c.png
  row $O/compare-open-entry-${s}x.png $T/a.png $T/b.png $T/c.png
  lab $T/o${s}2.png "before: 20 items ${s}x" $T/a.png
  lab $T/n${s}2.png "ours: 8 items + scrollbar ${s}x" $T/b.png
  lab $T/r_open$s.png "real Win2K" $T/c.png
  row $O/compare-open-long-${s}x.png $T/a.png $T/b.png $T/c.png
  lab $T/g${s}-1.png "ours GTK4 closed ${s}x" $T/a.png
  lab $T/g${s}0.png "ours GTK4 GtkDropDown open ${s}x" $T/b.png
  lab $T/r_open$s.png "real Win2K" $T/c.png
  row $O/compare-gtk4-dropdown-${s}x.png $T/a.png $T/b.png $T/c.png
done
# pixel zoom (8x) of the field + list top-left and arrow end: ours vs real
magick $V/n-1-0.png -crop 40x34+98+107 +repage -filter point -resize 800% $T/zl.png
magick $V/n-1-0.png -crop 30x34+474+107 +repage -filter point -resize 800% $T/zr.png
magick $R/winhistory-shutdown-dropdown-open.png -crop 40x34+64+128 +repage -filter point -resize 800% $T/rl.png
magick $R/winhistory-shutdown-dropdown-open.png -crop 30x34+304+128 +repage -filter point -resize 800% $T/rr.png
magick $T/zl.png $T/zr.png -background white +append $T/z.png; lab $T/z.png "ours 1x, 8x zoom" $T/a.png
magick $T/rl.png $T/rr.png -background white +append $T/r.png; lab $T/r.png "real Win2K, 8x zoom" $T/b.png
row $O/compare-zoom-open-8x.png $T/a.png $T/b.png
rm -rf $T; ls $O
