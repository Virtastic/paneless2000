#!/bin/bash
# personalized menus: short menu, chevron under the pointer, expanded
FD="$(cd "$(dirname "$0")/.." && pwd)"; O=/tmp/paneless-scratch/sh3; . $FD/tools/lib.sh
"$FD/tools/run.sh" cmd 'cp /tmp/fd/work/startmenu/rootfs/usr/local/bin/paneless-startmenu /usr/local/bin/; cp /tmp/fd/work/startmenu/rootfs/usr/share/paneless/startmenu/startmenu.css /usr/share/paneless/startmenu/'; sleep .5
"$FD/tools/smenv.sh" "personalized_menus=true popup_delay=${DELAY:-400}" "Accessories/Communications" "Accessories/Entertainment" "Accessories/Games" "Accessories/System Tools" "Accessories/Paint" "Internet Explorer" "Outlook Express"
openstart; hover 90 780; hover 252 774; shot $O/p1.png
hover 340 774 .1; for y in 790 810 830 850 862; do xd mousemove 336 $y; sleep .05; done; hover 334 872 .2; shot $O/p2.png; sleep 1.5; shot $O/p3.png; hover 334 700 1; shot $O/p4.png
