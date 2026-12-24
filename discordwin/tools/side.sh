#!/bin/bash
# side-by-side picture: tools/side.sh OUT.png "left title" LEFT "right title" RIGHT      (left: the real Windows 2000, right: ours)
FT=/usr/share/fonts/noto/NotoSans-Regular.ttf
magick \( \( -background white -fill black -font $FT -pointsize 13 label:" $2 " \) "$3" -background '#6b8ab0' -gravity west -append \) \( \( -background white -fill black -font $FT -pointsize 13 label:" $4 " \) "$5" -background '#6b8ab0' -gravity west -append \) \
  -background '#6b8ab0' -gravity north +smush 12 -bordercolor '#6b8ab0' -border 8 "$1"
