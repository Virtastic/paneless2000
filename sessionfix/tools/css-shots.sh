#!/bin/bash
# css-shots.sh THEME_DIR OUT_DIR [SCALE]: open a sample of GTK3 windows under Xvfb (filedlg/tools/run.sh
# harness, Ubuntu 26.04 userland) with THEME_DIR as PANELESS, save one PNG per window + each app's stderr.
set -u
THEME=$1; OUT=$2; SC=${3:-1}
P="$(cd "$(dirname "$0")/../.." && pwd)"; RUN=$P/filedlg/tools/run.sh
export NAME=sfcss; T=/tmp/paneless-scratch/fdt-$NAME
mkdir -p "$OUT"; rm -f "$OUT"/*.png "$OUT"/*.err
EXTRA_BINDS="--ro-bind $THEME /usr/share/themes/PANELESS" RES=${RES:-1280x900} $RUN start $SC >/dev/null
printf 'gtk-cursor-blink=false\ngtk-enable-animations=false\n' >> $T/home/.config/gtk-3.0/settings.ini
mkdir -p "$T/home/My Documents/Sample"; for i in 1 2 3; do echo hi > "$T/home/My Documents/file$i.txt"; done
# name | window title regex | command
while IFS='|' read -r n title cmd; do
  [ -z "$n" ] && continue
  $RUN cmd "$cmd 2>/tmp/t/$n.err"
  for i in $(seq 40); do $RUN x xdotool search --name "$title" >/dev/null 2>&1 && break; sleep 0.25; done
  $RUN x xdotool mousemove 0 0; sleep ${WAIT:-2.5}
  $RUN win "$title" "$OUT/$n.png" 2>/dev/null
  $RUN x xdotool search --name "$title" windowclose 2>/dev/null || true; sleep 0.3
  $RUN cmd "pkill -f ^${cmd%% *}" ; sleep 0.5
  cp $T/$n.err "$OUT/$n.err" 2>/dev/null
done <<'LIST'
mousepad|Mousepad|mousepad "/home/User/My Documents/file1.txt"
thunar|My Documents|thunar "/home/User/My Documents"
info|Information|zenity --info --text "The operation completed successfully."
question|Question|zenity --question --text "Do you want to save changes?"
entry|Entry|zenity --entry --text "Name:" --entry-text abc
list|Pick|zenity --list --title Pick --column A --column B 1 one 2 two 3 three
scale|Scale|zenity --scale --title Scale --text Volume --value 40
progress|Prog|zenity --progress --title Prog --text Working --percentage 60
forms|Forms|zenity --forms --title Forms --add-entry Name --add-password Pass --add-combo Pick --combo-values a|b
appfinder|Application Finder|xfce4-appfinder
fontview|Fonts|gnome-font-viewer
mpprefs|Preferences|mousepad --preferences
thsettings|File Manager Preferences|thunar-settings
screenshooter|Screenshot|xfce4-screenshooter
atril|Atril|atril
parole|Parole|parole
catfish|Catfish|catfish
LIST
$RUN stop
