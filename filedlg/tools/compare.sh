#!/bin/bash
# compare.sh ours.png real.png out.png [scale]  -> "ours | real" side by side (nearest-neighbour zoom)
S=${4:-2}
magick \( "$1" -filter point -resize $((S*100))% -background '#3a6ea5' -gravity north -splice 0x18 -fill white -font /usr/share/fonts/liberation/LiberationSans-Bold.ttf -pointsize 14 -annotate +0+2 'PANELESS (ours)' \) \
       \( "$2" -filter point -resize $((S*100))% -background '#3a6ea5' -gravity north -splice 0x18 -fill white -font /usr/share/fonts/liberation/LiberationSans-Bold.ttf -pointsize 14 -annotate +0+2 'Windows 2000 (real)' \) \
       -background '#3a6ea5' -gravity north +append -bordercolor '#3a6ea5' -border 6 "$3"
