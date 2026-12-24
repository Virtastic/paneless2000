#!/bin/bash
# work/pages (real screenshots, qa/install3) -> work/pages-new: the same with the new page picture and slide pasted in where
# the installer's layout puts them (simulated: the real installer was not run)
cd "$(dirname "${BASH_SOURCE[0]}")/../work" || exit 1; mkdir -p pages-new; cp pages/*.png pages-new/
f=(pages/*.png); magick "${f[0]}" -crop 404x555+0+47 +repage left.png
for i in 1 2 3 4; do magick "${f[$i]}" left.png -geometry +0+47 -composite "pages-new/$(basename "${f[$i]}")"; done
magick out/slides/${1:-1}/slide.png -resize 960x600 -crop 960x556+0+0 +repage s.png
magick "${f[5]}" s.png -geometry +0+46 -composite "pages-new/$(basename "${f[5]}")"; rm -f left.png s.png
