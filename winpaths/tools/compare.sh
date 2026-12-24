#!/bin/bash
# compare.sh SHOTS_DIR : build winpaths/screenshots/compare-*.png (before | after | real Win2K)
# from the shots.sh output (SHOTS_DIR/before, SHOTS_DIR/after) and winpaths/refs/.
D=$1; W="$(cd "$(dirname "$0")/.." && pwd)"; O=$W/screenshots; F=$W/../filedlg/refs; T=$(mktemp -d)
lab(){ local t=${2//%/%%}; t=${t//\\/\\\\}; magick "$1" -background '#d4d0c8' -font DejaVu-Sans -pointsize 13 -fill black label:"$t" +swap -gravity west -append -bordercolor white -border 4 "$3"; }
row(){ out=$1; shift; magick "$@" -background white -gravity north +append "$out"; }
# 1. Explorer address bar: /usr/bin
magick $D/before/exp-usrbin.png -crop 610x100+195+125 +repage $T/b1.png
magick $D/after/exp-usrbin.png -crop 610x100+195+125 +repage $T/a1.png
magick $W/refs/wp-win2000-scaling-200.png -crop 1100x70+1540+495 +repage -resize 50% $T/r1.png
lab $T/b1.png "BEFORE: /usr/bin shown as C:\\usr\\bin" $T/B1.png
lab $T/a1.png "AFTER: C:\\WINNT\\system32 (title: system32)" $T/A1.png
lab $T/r1.png "REAL Win2K (IE title bar, 200% DPI shot): C:\\WINNT\\system32" $T/R1.png
row $O/compare-address-system32.png $T/B1.png $T/A1.png $T/R1.png
# 2. typed %USERPROFILE%\My Documents
magick $D/before/exp-envvar.png -crop 610x330+195+125 +repage $T/b2.png
magick $D/after/exp-envvar.png -crop 610x330+195+125 +repage $T/a2.png
magick $W/refs/wh-win2000_03.png -crop 500x90+0+0 +repage $T/r2.png
lab $T/b2.png "BEFORE: typed %USERPROFILE%\\My Documents -> Cannot find" $T/B2.png
lab $T/a2.png "AFTER: resolves; My Documents (junction name, as Win2K)" $T/A2.png
lab $T/r2.png "REAL Win2K (winhistory.de, German): Address C:\\" $T/R2.png
row $O/compare-address-envvar.png $T/B2.png $T/A2.png $T/R2.png
# 3. Open dialog File name history
magick $D/before/fd-mru.png -crop 470x140+320+485 +repage $T/b3.png
magick $D/after/fd-mru.png -crop 470x140+320+485 +repage $T/a3.png
magick $F/gbg-openfile-win2000pro.png $T/r3.png
lab $T/b3.png "BEFORE: File name history = POSIX paths" $T/B3.png
lab $T/a3.png "AFTER: C:\\Documents and Settings\\... paths" $T/A3.png
lab $T/r3.png "REAL Win2K Open dialog (guidebookgallery)" $T/R3.png
row $O/compare-filedlg-mru.png $T/B3.png $T/A3.png $T/R3.png
# 4. typed %USERPROFILE%\...\a.txt in File name
magick $D/before/fd-typed.png -crop 600x360+200+180 +repage $T/b4.png
magick $D/after/fd-typing.png -crop 600x360+200+180 +repage $T/a4.png
lab $T/b4.png "BEFORE: %USERPROFILE%\\...\\a.txt -> File not found" $T/B4.png
lab $T/a4.png "AFTER: accepted, app gets /home/User/My Documents/Projects/a.txt" $T/A4.png
row $O/compare-filedlg-typed.png $T/B4.png $T/A4.png
# 5. games dialog (zenity fallback in the harness; yad on the image)
magick $D/before/game-msg.png -crop 560x135+220+293 +repage $T/b5.png
magick $D/after/game-msg.png -crop 560x135+220+293 +repage $T/a5.png
lab $T/b5.png "BEFORE: /home/User/Games/..." $T/B5.png
lab $T/a5.png "AFTER: C:\\Documents and Settings\\User\\Games\\..." $T/A5.png
row $O/compare-games-dialog.png $T/B5.png $T/A5.png
# 6. Run: C:\WINNT\system32
magick $D/before/run-winnt.png -resize 60% $T/b6.png
magick $D/after/run-winnt.png -resize 60% $T/a6.png
lab $T/b6.png "BEFORE: Run C:\\WINNT\\system32 -> Cannot find the file" $T/B6.png
lab $T/a6.png "AFTER: opens /usr/bin (harness default folder handler = baobab; Explorer on the image)" $T/A6.png
row $O/compare-run-winnt.png $T/B6.png $T/A6.png
rm -rf $T; ls $O
