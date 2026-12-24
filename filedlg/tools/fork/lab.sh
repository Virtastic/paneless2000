#!/bin/bash
# lab.sh in.png "caption" out.png : add a caption strip on top
magick "$1" +repage -background white -gravity northwest -splice 0x20 -font /usr/share/fonts/TTF/DejaVuSans.ttf -pointsize 13 -fill black -annotate +4+3 "$2" +repage "$3"
