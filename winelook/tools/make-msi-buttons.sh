#!/bin/bash
# make-msi-buttons.sh OUTDIR: the three buttons in front of a feature in an .msi's selection tree (32x16, 24 bit), as Windows 2000's
# Installer draws them: a raised button with the hard drive, the drive with a "1", or a red cross, and the small arrow of its menu.
set -e
out=$1; here=$(cd "$(dirname "$0")/../../.." && pwd); drive=$here/icons/theme/Win2K/16x16/devices/drive-harddisk.png
base=(-size 32x16 'xc:#FFFFFF' +antialias -stroke none
  -fill '#404040' -draw 'rectangle 0,0 30,15' -fill '#FFFFFF' -draw 'rectangle 0,0 29,14' -fill '#808080' -draw 'rectangle 1,1 29,14'
  -fill '#D4D0C8' -draw 'rectangle 1,1 28,13'
  -fill black -draw 'rectangle 21,6 25,6' -draw 'rectangle 22,7 24,7' -draw 'point 23,8')
magick "${base[@]}" "$drive" -geometry +3-1 -composite -type TrueColor "BMP3:$out/instlocal.bmp"
magick "${base[@]}" "$drive" -geometry +3-1 -composite \
  -fill '#FFFF00' -draw 'rectangle 3,2 7,10' -fill black -draw 'rectangle 5,3 5,8' -draw 'point 4,4' -draw 'rectangle 4,9 6,9' -type TrueColor "BMP3:$out/instadvert.bmp"
magick "${base[@]}" -fill '#FF0000' \
  -draw "$(for i in 0 1 2 3 4 5 6 7; do echo "rectangle $((6+i)),$((3+i)) $((7+i)),$((3+i)) rectangle $((13-i)),$((3+i)) $((14-i)),$((3+i))"; done)" -type TrueColor "BMP3:$out/instabsent.bmp"
