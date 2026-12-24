#!/bin/bash
# ico2png.sh <icon.ico|png> <out-prefix>  -> <out-prefix>-32.png -48.png -64.png
in=$1; out=$2
mapfile -t frames < <(magick identify -format '%p %w %z %k\n' "$in" 2>/dev/null)
for S in 32 48 64; do
  best=""; bestd=-1; bestc=-1; big=""; bigw=0
  for fr in "${frames[@]}"; do
    read -r p w d c <<<"$fr"
    if [ "$w" = "$S" ]; then
      if [ "$d" -gt "$bestd" ] || { [ "$d" = "$bestd" ] && [ "$c" -gt "$bestc" ]; }; then best=$p; bestd=$d; bestc=$c; fi
    fi
    if [ "$w" -gt "$bigw" ]; then big=$p; bigw=$w; fi
  done
  if [ -n "$best" ]; then magick "$in[$best]" -alpha on PNG32:"$out-$S.png"
  elif [ "$bigw" -gt "$S" ]; then magick "$in[$big]" -alpha on -filter Lanczos -resize ${S}x${S} PNG32:"$out-$S.png"
  else # upscale: crisp pixels from the best frame that divides S, else nearest
    src=""; for fr in "${frames[@]}"; do read -r p w d c <<<"$fr"; [ $((S % w)) = 0 ] && [ "$w" -ge "${srcw:-0}" ] && { src=$p; srcw=$w; }; done; srcw=
    [ -n "$src" ] || src=$big
    magick "$in[$src]" -alpha on -filter point -resize ${S}x${S} PNG32:"$out-$S.png"
  fi
done
