#!/bin/bash
# every test in turn, pictures to ../shots/1x and ../shots/2x: t-every.sh [1|2 ...]
cd "$(dirname "$0")"
for s in ${*:-1 2}; do
  o=../shots/${s}x; mkdir -p $o; [ $s = 2 ] && export RES=2400x1600 || unset RES
  for t in t-all.sh t-keyring.sh t-net.sh t-inhibit.sh t-osk.sh t-print.sh; do echo "== $t $s"; ./$t $s $o 2>&1 | tail -n 3; ./run.sh stop >/dev/null 2>&1; done
done
