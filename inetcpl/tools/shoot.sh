#!/bin/bash
# shoot.sh SCALE: every tab and sub-dialog, on a new home, browser never started -> screenshots/s<scale>-*.png
D="$(cd "$(dirname "$0")" && pwd)"; S=${1:-1}; O="$D/../screenshots"; mkdir -p "$O"; export TMO=60 WAIT=0.9 SC=$S
[ "$S" = 2 ] && export RES=2400x1600 || export RES=1024x768
"$D/run.sh" start "$S" | head -1
IP="Internet Properties"
tab() { "$D/clickid.sh" "$IP" $(( $1 * S )) $(( 14 * S )); }
btn() { TAB=1 "$D/dlu.sh" "$IP" "$@"; }
shot() { "$D/run.sh" shot "$O/s$S-$1.png"; }
esc() { "$D/run.sh" x xdotool key Escape; sleep 0.5; }
WAIT=3 "$D/dlg.sh" General; shot general
btn 126 108 53 14; shot delete-files; esc;  btn 183 108 53 14; shot settings; esc; btn 183 168 53 14; shot clear-history; esc
btn 7 197 56 14; shot colors; esc; btn 68 197 56 14; shot fonts; esc; btn 129 197 56 14; shot languages; esc; btn 190 197 55 14; shot accessibility; esc
tab 75; shot security; btn 89 193 72 14; shot custom-level; esc
tab 130; shot content; btn 176 137 60 14; shot autocomplete; esc
tab 187; shot connections; btn 184 187 54 14; shot lan; esc
tab 250; shot programs; tab 310; shot advanced
