#!/bin/bash
# splash for the GIMP: package logo (gimp-logo.png, 128 px) on a white card with a Win2K bevel; drawn, no downloaded art
F=${1:?image root}; O="$(dirname "$0")/../rootfs/usr/share/paneless/linuxapps/defaults/gimp/GIMP/3.2/splashes/splash.png"
T=$F/usr/share/fonts/truetype/liberation; B=$(ls $T/LiberationSans-Bold.ttf $T/../liberation2/LiberationSans-Bold.ttf 2>/dev/null | head -1); R=${B/-Bold/-Regular}
magick -size 420x260 xc:'#d4d0c8' \
  -fill white -draw 'rectangle 12,12 407,190' -fill '#808080' -draw 'line 11,11 408,11 line 11,11 11,191' -fill white -draw 'line 11,191 408,191 line 408,11 408,191' \
  \( $F/usr/share/gimp/3.0/images/gimp-logo.png -resize 112x112 \) -geometry +30+46 -composite \
  -font "$B" -pointsize 40 -fill black -annotate +165+96 'The GIMP' -font "$R" -pointsize 13 -annotate +168+122 'GNU Image Manipulation Program' \
  -fill white -draw 'line 0,0 419,0 line 0,0 0,259' -fill '#404040' -draw 'line 0,259 419,259 line 419,0 419,259' -fill '#808080' -draw 'line 1,258 418,258 line 418,1 418,258' "$O"
