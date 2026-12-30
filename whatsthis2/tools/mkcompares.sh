#!/bin/bash
# mkcompares.sh: screenshots/compare-*.png = before (current tree) | ours (whatsthis2) | real Windows 2000
set -e
W2="$(cd "$(dirname "$0")/.." && pwd)"; S=$W2/screenshots; R=$W2/refs; TMP=$(mktemp -d); BG='#3a6ea5'
col() {  # col OUT.png IMG CAPTION [crop]
  local im=$2; [ -n "$4" ] && { magick "$2[0]" -crop "$4" +repage $TMP/crop.png; im=$TMP/crop.png; }
  magick -background "$BG" -fill white -font DejaVu-Sans -pointsize 13 label:"$3" "$im[0]" -gravity northwest -append "$1"
}
row() {  # row OUT.png col1.png col2.png ...
  local out=$1; shift
  magick "$@" -background "$BG" -gravity west -splice 12x0 -gravity north +append -bordercolor "$BG" -border 10 "$out"
}
three() {  # three NAME "title" [ref ref-caption ref-crop]
  col $TMP/a.png $S/before/$1.png "before: current tree"
  col $TMP/b.png $S/ours/$1.png "PANELESS + whatsthis2: $2"
  col $TMP/c.png "$3" "$4" "$5"
  row $S/compare-$1.png $TMP/a.png $TMP/b.png $TMP/c.png
}
three folderoptions-adv-hideext "item 'Hide file extensions…'" $R/lwc-w2k-folderoptions-view.gif "real Win2K: same tree, same items (lwc.de)"
three folderoptions-adv-hidden "group 'Hidden files and folders'" $R/sams-05fig03.jpg "real Win2K What's This? popup (Sams Win2K, fig 5.3)"
three taskbar-sm-cpanel "item 'Expand Control Panel'" $R/sams-05fig03.jpg "real Win2K What's This? popup (Sams Win2K, fig 5.3)"
three driveprops-label "drive label field" $R/sams-05fig03.jpg "real Win2K What's This? popup (Sams Win2K, fig 5.3)"
three driveprops-hardware "'All disk drives:' list" $R/ms-uxguide-win2k-whatsthis-mouse.gif "real Win2K popup (MS UX guide; greyscale)"
three fileprops-name "file name field" $R/sams-05fig03.jpg "real Win2K What's This? popup (Sams Win2K, fig 5.3)"
# paragraph spacing: zoom on the popups
col $TMP/a.png $S/before/fileprops-readonly.png "before: paragraphs run on" 290x110+155+360
col $TMP/b.png $S/ours/fileprops-readonly.png "ours: 5 px (\\sb75) between paragraphs" 290x110+155+360
col $TMP/c.png $R/ms-foxpro-whatsthis-popup.gif "real WinHelp 4 popup: paragraph gap" 330x90+100+298
for f in a b c; do magick $TMP/$f.png -filter point -resize 200% $TMP/$f.png; done
row $S/compare-paragraph-spacing.png $TMP/a.png $TMP/b.png $TMP/c.png
# popup colour: ours, ours run through the same greyscale conversion as the book scan, the book scan
magick $S/ours/fileprops-readonly.png -crop 290x110+155+360 +repage $TMP/o.png
magick $TMP/o.png -fx '(max(max(r,g),b)+min(min(r,g),b))/2' -colorspace Gray $TMP/og.png
L=$(magick $TMP/og.png -crop 40x6+100+90 -format '%[fx:round(mean*255)]' info:)
col $TMP/a.png $TMP/o.png "ours: #FFFFE1 (COLOR_INFOBK)"
col $TMP/b.png $TMP/og.png "ours greyscaled like the scan: popup $L (white = 255)"
col $TMP/c.png $R/sams-05fig03.jpg "real Win2K scan (Sams 5.3): popup 241, white field 254" 290x110+210+170
row $S/compare-popup-colour.png $TMP/a.png $TMP/b.png $TMP/c.png
rm -r $TMP; ls -1 $S/compare-*.png
