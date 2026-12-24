#!/bin/bash
# compare-*.png in popups/: reference (when there is one) | before | after at scale 1 | after at scale 2, shown at half size. Each picture is cut to the window.
FONT=${FONT:-$(fc-match -f '%{file}' sans)}; cd "$(dirname "$0")/.."; T=$(mktemp -d); B='#3a6ea5'
# the window alone: icons and taskbar are left out, then the desktop colour is trimmed
win() { local f=$1 s=$2 o=$3; read -r w h < <(magick identify -format '%w %h' "$f"); magick "$f" -crop $((w-110*s))x$((h-30*s))+$((110*s))+0 +repage -bordercolor "$B" -border 1 -fuzz 2% -trim +repage -bordercolor "$B" -border $((8*s)) "$o"; }
corner() { local f=$1 s=$2 o=$3; read -r w h < <(magick identify -format '%w %h' "$f"); magick "$f" -crop $((420*s))x$((130*s))+$((w-420*s))+$((h-130*s)) +repage "$o"; }
row() { # NAME CUT REF BEFORE AFTER1 AFTER2
  local n=$1 cut=$2 a=(); [ -n "$3" ] && { magick "$3" $T/r.png; l='Windows 2000 (screenshot)'; case "$3" in *tpl-*) l='Windows 2000 dialog resource (drawn, no screenshot found)';; esac; a+=(-label "$l" $T/r.png); }
  if [ -n "$4" ]; then $cut "shots/before/$4" 1 $T/b.png; a+=(-label 'before' $T/b.png); fi
  [ -n "$5" ] && { $cut "shots/1x/$5" 1 $T/1.png; a+=(-label 'now, scale 1' $T/1.png); }
  [ -n "$6" ] && { $cut "shots/2x/$6" 2 $T/2.png; magick $T/2.png -filter box -resize 50% $T/2h.png; a+=(-label 'now, scale 2 (half size)' $T/2h.png); }
  magick montage -font "$FONT" -pointsize 12 "${a[@]}" -tile 2x -geometry '+8+8' -background white compare-$n.png; echo "compare-$n.png"; }
cat2() { magick "$1" -filter box -resize 50% "$3"; }
both() { case "$1" in *before*) corner "$@";; *) win "$@";; esac; }   # a balloon before, a box now
osk() { local f=$1 s=$2 o=$3; case $f in *before*) magick "$f" -crop 1280x208+0+792 +repage "$o"; return;; esac   # the window lies over the icons: its frame is 3 px + caption around the key field (#0a246a)
  local g; g=$(magick "$f" -crop $((900*s))x$((950*s))+0+0 +repage -fill white +opaque '#0a246a' -trim -format '%w %h %X %Y' info:); read -r w h x y <<< "${g//+/}"; magick "$f" -crop $((w+6*s))x$((h+24*s))+$((x-3*s))+$((y-21*s)) +repage "$o"; }
R=refs
row end-program win $R/tpl-endprogram.png hang.png hang.png hang.png
row unplug-eject win $R/tpl-hotplug.png '' hp-main.png hp-main.png
row stop-device win $R/tpl-stop.png '' hp-confirm.png hp-confirm.png
row safe-to-remove win $R/tpl-safe.png '' safe-menu.png safe-menu.png
row unsafe-removal win '' '' unsafe.png unsafe.png
row unsafe-removal-icon-off win $R/tpl-unsafe.png '' unsafe-offer.png unsafe-offer.png
row low-battery both '' low.png low.png low.png
row critical-battery both '' critical.png critical.png critical.png
row standby-failed win '' '' standby2.png standby2.png
row disk-failure win '' '' smart.png smart.png
row disk-space win '' '' disklow.png disklow.png
row keyring win '' keyring-unlock.png keyring-unlock.png keyring-unlock.png
row ssh-key win '' '' sshkey.png sshkey.png
row wifi-key win '' net-wifi.png net-wifi.png net-wifi.png
row vpn-password win $R/connect-real.gif net-pptp.png net-pptp.png net-pptp.png
row keyboard osk $R/osk-real.png onboard.png onboard-win.png onboard-win.png
FULL=1 row keyboard-docked cat2 "" "" onboard-dock.png ""
row printer-error win '' '' print-err.png print-err.png
row out-of-paper corner '' '' print-paper.png print-paper.png
row standby-question win '' '' inhibit.png inhibit.png
rm -r $T
