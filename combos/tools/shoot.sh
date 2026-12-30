#!/bin/bash
# shoot.sh OUTPREFIX SCALE [themes-dir] [nomodule]: combo3.py closed + each popup, full-screen shots
cd "$(dirname "$0")"
OUT=$1; SC=${2:-1}; export THEMES=${3:-/tmp/paneless-scratch/combos-t/themes}
export NAME=s$SC
MOD="GTK3_MODULES=/usr/local/lib/paneless/combos/libpaneless-combos.so"; [ "$4" = nomodule ] && MOD=
RES=$([ $SC = 2 ] && echo 1200x800 || echo 600x400) ./run.sh start $SC >/dev/null
for i in -1 0 1 2; do
  ./run.sh cmd "pkill -f '^python3 /tmp/cb/[c]ombo3'"; sleep 0.7
  ./run.sh cmd "$MOD python3 /tmp/cb/combo3.py $i"; sleep 3
  ./run.sh shot "$OUT-$SC-$i.png"
done
./run.sh cmd "pkill -f '^python3 /tmp/cb/[c]ombo3'"; sleep 0.5
grep -v "Theme parsing\|Locale\|fallback\|^$" /tmp/paneless-scratch/cbt-$NAME/cmd.log | sort | uniq -c | head
./run.sh stop
