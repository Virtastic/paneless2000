#!/bin/bash
# click the control at dialog units x y w h in window "$1"; a property page has its origin at 8,30 (TAB=1)
D="$(dirname "$0")"; t="$1"; o=0; p=0; [ -n "$TAB" ] && { o=8; p=30; }; S=${SC:-1}
"$D/clickid.sh" "$t" $(( (($2*3/2 + $4*3/4) + o) * S )) $(( (($3*13/8 + $5*13/16) + p) * S )) ${6:-1}
