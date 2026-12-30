#!/bin/bash
# sdtry.sh [css] -> geometry of the patched Shut Down dialog at 1x
P=/path/to/paneless2000
T=/tmp/paneless-scratch/hb-f4; F=/var/tmp/paneless-fidelity4
cp $F/pw3/b/sounds/rootfs/usr/local/lib/paneless/shutdown-dialog.py $T/root/usr/local/lib/paneless/shutdown-dialog-f4.py
export NAME=f4; OUT=${OUT:-$F/sd-after.png}
E=""; [ -n "$1" ] && { cp "$1" $T/x.css; E="F4CSS=/tmp/t/x.css"; }
$P/helpbtn/tools/run.sh x xdotool search --name "Shut Down Windows" windowclose 2>/dev/null; sleep 0.5
$P/helpbtn/tools/run.sh cmd "$E GTK3_MODULES=/usr/local/lib/paneless/combos/libpaneless-combos.so python3 /usr/local/lib/paneless/shutdown-dialog-f4.py"; sleep 2.5
$P/helpbtn/tools/run.sh win "Shut Down Windows" $OUT
cd $F; identify $OUT | awk '{print $3}'; ./py sdm.py $OUT | grep -v "frame\|dark"; ./py btn.py $OUT 300 236 | sed 's/(2[34][0-9], .000000.), //g'
