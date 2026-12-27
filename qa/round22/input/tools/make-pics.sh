#!/bin/bash
# make-pics.sh RES OUT : the small pictures of the status bars and candidate windows. RES holds the unpacked resources of the CD's IMEs, one folder a
# file (NAME/.rsrc/...). The button colour of those days (#c0c0c0) becomes see-through, so that the bars take the scheme's own.
R=$1; O=$2; mkdir -p "$O"
b() { magick "$R/$1" -alpha set -fill none -opaque '#c0c0c0' -define png:exclude-chunks=date,time -strip "$O/$2.png"; }
i() { magick "$R/$1[0]" -strip "$O/$2.png"; }
for n in 13 14 15 16 17 195 196 119 120 121 122 123 128 130 166 167; do b imejp.ime/.rsrc/0/BITMAP/$n.bmp jp-$n; done
for n in 1 5 7 8 9 10 11; do i imejp.ime/.rsrc/0/ICON/$n.ico jp-icon$n; done
for n in 106 132 108 133 110 114 119 120; do b imekr98u.ime/.rsrc/1042/BITMAP/$n.bmp kr-$n; done
for n in 2 3 4 5 6 7; do i imekr98u.ime/.rsrc/1042/ICON/$n.ico kr-icon$n; done
for n in 264 272 776 784 792 800 824 832 840 848 856 872 888 896; do b Pintlgnt.ime/.rsrc/2052/BITMAP/$n.bmp py-$n; done
i Pintlgnt.ime/.rsrc/2052/ICON/2.ico py-icon
for n in 512 520 528 536 544 552 776 784 792 800 816 856 872; do b TINTLGNT.IME/.rsrc/1028/BITMAP/$n.bmp tw-$n; done
i TINTLGNT.IME/.rsrc/1028/ICON/3.ico tw-icon
b CINTLGNT.IME/.rsrc/BITMAP/776.bmp cj-776; i "$(cd "$R" && ls CINTLGNT.IME/.rsrc/ICON/3.ico)" cj-icon
for n in CANDD CANDDP CANDE CANDEP CANDH CANDHP CANDU CANDUP CANDINF1 CANDSEL ENGLISH FULLSHAPE HALFSHAPE NOSYMBOL SYMBOL SOFTKBD NOSOFTKBD; do b winpy.ime/.rsrc/BITMAP/$n.bmp wpy-$n; done
for n in winpy winsp winzm; do b $n.ime/.rsrc/BITMAP/CHINESE.bmp $n-CHINESE; i $n.ime/.rsrc/ICON/2.ico $n-icon; done
for n in phon chajei quick winar30; do b $n.ime/.rsrc/BITMAP/256.bmp $n-256; i $n.ime/.rsrc/ICON/3.ico $n-icon; done
for n in 273 275 276 278 290 304 305 306 307 308 309; do b phon.ime/.rsrc/BITMAP/$n.bmp ph-$n; done
for n in 1 3; do i indicdll.dll/.rsrc/ICON/$n.ico pen-$n; done
