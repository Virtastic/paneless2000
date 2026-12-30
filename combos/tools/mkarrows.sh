#!/bin/bash
# Win2K drop-down arrow glyph (7x4 triangle) for the 14x15 interior of the 16x17 arrow button.
# Writes combo-arrow{,-disabled}{,@2}.png into the theme's gtk-3.0/assets and gtk-4.0/assets.
P="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
tri() { # $1 colour, $2 dx, $3 dy -> magick draw primitives at 1x
  for r in 0 1 2 3; do echo "rectangle $((3+r+$2)),$((5+r+$3)) $((9-r+$2)),$((5+r+$3))"; done | sed "s/^/fill $1 /"; }
mk() { # $1 out, draw list on stdin
  magick -size 14x15 xc:none -draw "@-" "$1"
  magick "$1" -filter point -resize 200% "${1%.png}@2.png"; }
for v in gtk-3.0 gtk-4.0; do
  A=$P/rootfs/usr/share/themes/PANELESS/$v/assets; mkdir -p $A
  tri '#000000' 0 0 | mk $A/combo-arrow.png
  { tri '#ffffff' 1 1; tri '#808080' 0 0; } | mk $A/combo-arrow-disabled.png
done
