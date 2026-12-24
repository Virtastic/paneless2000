#!/bin/bash
# prints "X Y" of the Unplug or Eject Hardware icon (its green arrow) in a screenshot: iconpos.sh SCALE PNG
s=$1; read -r w h < <(magick identify -format '%w %h' "$2"); X=$((w-240*s)); Y=$((h-28*s))
g=$(magick "$2" -crop $((240*s))x$((28*s))+$X+$Y +repage -alpha off -fx '(g>0.45 && r<0.35 && b<0.35)?1:0' -trim -format '%w %h %X %Y' info:); read -r a b x y <<< "${g//+/}"; echo "$((X+x+a/2)) $((Y+y+b/2+2*s))"
