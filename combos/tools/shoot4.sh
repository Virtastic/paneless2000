#!/bin/bash
# shoot4.sh OUTPREFIX SCALE: combo4.py (GTK4) closed + each popup
cd "$(dirname "$0")"
OUT=$1; SC=${2:-1}; export THEMES=${3:-/tmp/paneless-scratch/combos-t/themes}
export NAME=g$SC
RES=$([ $SC = 2 ] && echo 1200x800 || echo 600x400) ./run.sh start $SC >/dev/null
for i in -1 0 1 2; do
  ./run.sh cmd "pkill -f '^python3 /tmp/cb/[c]ombo4'"; sleep 0.7
  ./run.sh cmd "python3 /tmp/cb/combo4.py $i"; sleep 3.5
  ./run.sh shot "$OUT-$SC-$i.png"
done
./run.sh cmd "pkill -f '^python3 /tmp/cb/[c]ombo4'"; sleep 0.5
grep "Theme parsing" /tmp/paneless-scratch/cbt-$NAME/cmd.log | grep combos | sort -u | head
./run.sh stop
