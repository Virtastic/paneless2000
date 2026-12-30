#!/usr/bin/env bash
# Rebuild every generated file under installer/rootfs from sources (host tool; needs
# ImageMagick 7 "magick", rsvg-convert, python3-gi + cairo + Pango; no Pillow).
#   - watermark flag-grid masks (1x..4x) from the real Win2K Setup capture in refs/
#   - flag + wordmark SVGs (copies of ../assets/reference)
#   - "paneless-setup" icon (syssetup.dll icon 81, the GUI-mode Setup icon) in hicolor
#   - installer whitelabel images + slides (render_provision.py)
set -euo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"
R="$HERE/rootfs"
SH="$R/usr/share/paneless/installer"
REF="$HERE/refs/gbg-installation-complete-win2000pro.png"
mkdir -p "$SH"

echo "== watermark grid masks"
# 164x313 watermark at (71,69). Solid navy = the big flag grid; the background is a
# navy/black checker, so a 2x1 + 1x2 opening keeps only the solid areas. The flag box
# and the wordmark are drawn as vectors, so their areas are blanked.
magick "$REF" -crop 164x313+71+69 +repage -fill black -opaque white -fill white -opaque '#000080' \
  -fill black +opaque white -morphology Open Rectangle:2x1 -morphology Open Rectangle:1x2 \
  -fill black -draw "rectangle 71,0 163,93" -draw "rectangle 0,0 163,60" -draw "rectangle 0,270 163,312" \
  -alpha copy -fill white -colorize 100 "$SH/gridmask-1x.png"
for k in 2 3 4; do
  magick "$REF" -crop 164x313+71+69 +repage -fill black -opaque white -fill white -opaque '#000080' \
    -fill black +opaque white -morphology Open Rectangle:2x1 -morphology Open Rectangle:1x2 \
    -fill black -draw "rectangle 71,0 163,93" -draw "rectangle 0,0 163,60" -draw "rectangle 0,270 163,312" \
    -filter point -resize $((k * 400))% -blur 0x$((k * 2)) -resize 25% -threshold 50% \
    -alpha copy -fill white -colorize 100 "$SH/gridmask-${k}x.png"
done

echo "== logos: pre-rendered PNGs at 1x-4x (no librsvg GIR needed at runtime)"
FLAGSVG=$(mktemp --suffix=.svg); WORDSVG=$(mktemp --suffix=.svg)
# 16-colour Setup palette for the flag; the wordmark goes white on the navy watermark
sed -e 's/#f3632e/#ff0000/g' -e 's/#66c557/#008000/g' -e 's/#3d87cf/#0000ff/g' -e 's/#fac705/#ffff00/g' \
  "$ROOT/assets/reference/Windows_Logo_(1992-2001).svg" > "$FLAGSVG"
sed -e 's/<path /<path fill="#ffffff" /g' "$ROOT/assets/reference/Microsoft_Windows_2000_wordmark.svg" > "$WORDSVG"
for k in 1 2 3 4; do
  rsvg-convert -w $((50 * k)) -h $((42 * k)) --keep-aspect-ratio "$FLAGSVG" -o "$SH/flag-${k}x.png"
  rsvg-convert -w $((146 * k)) -h $((25 * k)) --keep-aspect-ratio "$WORDSVG" -o "$SH/wordmark-${k}x.png"
done
rm -f "$FLAGSVG" "$WORDSVG" "$SH/windows-flag.svg" "$SH/windows2000-wordmark.svg"

echo "== paneless-setup icon (syssetup.dll #81: 16/32/48, 4 bpp)"
ICO="$HERE/sources/syssetup.dll_14_81.ico"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
magick "$ICO" "$T/f-%d.png"
for f in "$T"/f-*.png; do s=$(magick identify -format %w "$f"); cp "$f" "$T/n$s.png"; done
put() { install -d "$R/usr/share/icons/hicolor/$1/apps"; magick "$2" -filter point -resize "$3" "$R/usr/share/icons/hicolor/$1/apps/paneless-setup.png"; }
put 16x16 "$T/n16.png" 16x16;   put 16x16@2 "$T/n16.png" 32x32
put 22x22 "$T/n16.png" 22x22;   put 24x24 "$T/n16.png" 24x24      # small sizes: from the 16 px frame, padded below
put 32x32 "$T/n32.png" 32x32;   put 32x32@2 "$T/n32.png" 64x64
put 48x48 "$T/n48.png" 48x48;   put 48x48@2 "$T/n48.png" 96x96
put 64x64 "$T/n32.png" 64x64;   put 96x96 "$T/n48.png" 96x96;  put 128x128 "$T/n32.png" 128x128
put 256x256 "$T/n32.png" 256x256
# 22/24: centre the native 16 px frame instead of resampling it
for s in 22 24; do magick "$T/n16.png" -background none -gravity center -extent ${s}x${s} "$R/usr/share/icons/hicolor/${s}x${s}/apps/paneless-setup.png"; done
# the pixel-doubled @2 sizes stay sharp because they are exact 2x/3x/4x/8x point scales

echo "== installer whitelabel (images + slides)"
python3 -I "$HERE/tools/render_provision.py" "$ROOT" "$R/usr/share/paneless/desktop-provision"
echo "done"
