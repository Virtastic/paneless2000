#!/bin/bash
# side by side: compare.sh out.png real.jpg ours.png "caption real" "caption ours" ; the real one is scaled to our width if smaller
export PATH=/usr/bin:$PATH
out=$1 real=$2 ours=$3; cr=${4:-Real: Outlook Express 5 on Windows 2000} co=${5:-Ours}
w=$(identify -format %w "$ours"); f=/usr/share/fonts/TTF/DejaVuSans.ttf; [ -f $f ] && F="-font $f"
t=$(mktemp -d); magick "$real" -resize "${w}x" $t/a.png; cp "$ours" $t/b.png
for i in a b; do c=$cr; [ $i = b ] && c=$co; magick $t/$i.png -background '#404040' -gravity north -splice 0x26 -fill white $F -pointsize 15 -annotate +0+4 "$c" $t/$i-c.png; done
magick $t/a-c.png $t/b-c.png -background '#404040' -gravity north +smush 12 "$out"; rm -r $t
