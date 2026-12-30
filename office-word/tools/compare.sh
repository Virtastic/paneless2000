#!/bin/bash
# build office-word/compare-*.png (left: real Word 2000 refs, right: PANELESS Writer shots)
cd "$(dirname "$0")/.."; R=refs; S=shots; TMP=$(mktemp -d)
lab() { magick "$1" -background '#ffffff' -gravity north -splice 0x26 -font DejaVu-Sans -pointsize 16 -fill black -annotate +0+4 "$2" "$3"; }
pair() { # out leftimg lefttitle rightimg righttitle
  lab "$2" "$3" $TMP/l.png; lab "$4" "$5" $TMP/r.png
  magick $TMP/l.png -gravity east -background "#808080" -splice 12x0 $TMP/l2.png; magick $TMP/l2.png $TMP/r.png -background white -gravity north +append "$1"; echo "$1"; }
REAL="Real Word 2000 on Windows 2000"; OURS="PANELESS: LibreOffice Writer as Word"
# whole window 1x (ref = Word quadrant of the Wikipedia Office 2000 screenshot, 1024 px wide)
magick $R/wikipedia-office2000-win2000.png -crop 1024x768+0+0 +repage $TMP/refwin.png
pair compare-window-1x.png $TMP/refwin.png "$REAL (1024x768 quadrant)" $S/w1x-window.png "$OURS, 1x 1024x768"
# whole window 2x: ref pixel-doubled vs native 2400x1600 2x shot, both shown at 50%
magick $TMP/refwin.png -resize 100% $TMP/refwin50.png; magick $S/w2x-window.png -resize 50% $TMP/w2x50.png
pair compare-window-2x.png $TMP/refwin50.png "$REAL (1x; shown at 50% of a 2x render)" $TMP/w2x50.png "$OURS, 2x 2400x1600 (shown at 50%)"
# toolbars
magick $R/wikipedia-office2000-win2000.png -crop 1024x36+0+40 +repage -scale 200% $TMP/t1.png
magick $R/word2000-two-rows-full-toolbars-msedu.png -crop 600x50+0+50 +repage -scale 340% $TMP/t2.png
magick $TMP/t1.png $TMP/t2.png -background white -gravity south -splice 0x8 -append $TMP/tref.png
magick $S/w1x-window.png -crop 1024x36+0+36 +repage -scale 200% $TMP/o1.png
magick $S/w2x-window.png -crop 2048x72+0+72 +repage $TMP/o2.png
magick $TMP/o1.png $TMP/o2.png -background white -gravity south -splice 0x8 -append $TMP/tours.png
lab $TMP/tref.png "$REAL: default one-row personalized toolbars (top, 200%) and full buttons on two rows (bottom)" $TMP/a.png
lab $TMP/tours.png "$OURS: 1x at 200% (top) and native 2x (bottom)" $TMP/b.png
magick $TMP/a.png $TMP/b.png -gravity south -background "#808080" -splice 0x0 -append compare-toolbars.png; echo compare-toolbars.png
# status bar
magick $R/wikipedia-office2000-win2000.png -crop 1024x42+0+728 +repage -scale 200% $TMP/s1.png
magick $S/w1x-window.png -crop 1024x40+0+700 +repage -scale 200% $TMP/s2.png
magick $S/w2x-window.png -crop 2048x90+0+1458 +repage $TMP/s3.png
lab $TMP/s1.png "$REAL (200%)" $TMP/a.png; lab $R/word2000-statusbar-diagram-babani.png "$REAL (Babani 'Word 2000 Explained')" $TMP/a2.png
lab $TMP/s2.png "$OURS 1x (200%)" $TMP/b.png; lab $TMP/s3.png "$OURS 2x (native)" $TMP/b2.png
magick $TMP/a.png $TMP/a2.png $TMP/b.png $TMP/b2.png -gravity south -background "#808080" -splice 0x0 -append compare-statusbar.png; echo compare-statusbar.png
# menus
crop() { x=$(( $2>10 ? $2-10 : 0 )); magick $S/w1x-menu-$1.png -crop 470x${3:-560}+$x+0 +repage $TMP/m-$1.png; }
crop File 0; crop Edit 30; crop View 62; crop Insert 100; crop Format 145; crop Tools 185; crop Table 222; crop Window 266 200; crop Help 307 200
magick $S/w1x-menu-View-Toolbars.png -crop 500x330+0+0 +repage $TMP/m-VT.png
magick $R/word2000-file-menu-full-babani.png $R/word2000-file-menu-personalized-csun.gif -background white -gravity north +append $TMP/rf.png
pair compare-menu-File.png $TMP/rf.png "$REAL: full File menu (Babani) and personalized short form (CSUN)" $TMP/m-File.png "$OURS"
pair compare-menu-View.png $R/word2000-view-menu-babani.png "$REAL (Babani)" $TMP/m-View.png "$OURS"
pair compare-menu-View-Toolbars.png $R/word2000-view-toolbars-list-babani.png "$REAL View > Toolbars (Babani)" $TMP/m-VT.png "$OURS"
pair compare-menu-Table.png $R/word2000-table-menu-personalized-babani.png "$REAL (Babani; personalized + Insert/Delete submenus)" $TMP/m-Table.png "$OURS (full menu)"
for m in Edit Insert Format Tools Window Help; do
  pair compare-menu-$m.png $R/word2000-menu-descriptions-babani.png "$REAL: menu contents as described in Babani (no screenshot found)" $TMP/m-$m.png "$OURS"
done
for f in compare-*.png; do magick "$f" +repage "$f"; done
rm -rf $TMP
