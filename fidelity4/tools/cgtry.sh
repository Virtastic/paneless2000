#!/bin/bash
# cgtry.sh: fresh theme copy -> fix-caption-gradient.py -> restart harness f4 -> caption shots
P=/path/to/paneless2000
S=/tmp/paneless-scratch; F=/var/tmp/paneless-fidelity4
export NAME=f4 MB=${MBDIR:-$F/mb} TH=$F/themes-t5; [ -n "$ORIG" ] && TH=$F/themes
H=$P/helpbtn/tools/run.sh
SC=${1:-1}
$H stop
rm -rf $F/themes-t5; cp -a $F/themes $F/themes-t5
[ -n "$ORIG" ] || python3 $P/fidelity4/fix-caption-gradient.py "$F/themes-t5/Redmond97 Millennium" || exit 1
$H start $SC >/dev/null
R=$S/hb-f4/root
mkdir -p $R/usr/local/lib/paneless/combos $R/usr/share/paneless/security
cp $F/iso/m2k/usr/local/lib/paneless/combos/libpaneless-combos.so $R/usr/local/lib/paneless/combos/
cp -a $F/iso/m2k/usr/share/paneless/security/. $R/usr/share/paneless/security/
cp $F/pw3r/b/sounds/rootfs/usr/local/lib/paneless/shutdown-dialog.py $R/usr/local/lib/paneless/shutdown-dialog-f4.py
cp $S/wins.py $S/hb-f4/wins.py 2>/dev/null
grep -i "error\|warning.*theme\|failed" $S/hb-f4/marco.log | grep -v -i "locale\|unsetenv" | head
