#!/bin/bash
# screenshots of the three Task Manager tabs (run inside xrun.sh)
python3 $PROJ/sounds/rootfs/usr/local/lib/paneless/shutdown-dialog.py shutdown >/dev/null 2>&1 &
S=$!
sleep 1
for t in 0 1 2; do
  python3 $PANELESS_SECURITY_LIB/taskmgr.py --tab=$t >$E/tm-$t.log 2>&1 &
  P=$!
  sleep ${WAIT:-4}
  import -window root $SEC/screenshots/tm-$t.png
  kill $P 2>/dev/null; sleep 0.5
done
kill $S 2>/dev/null
grep -v -i "theme parsing" $E/tm-*.log | grep -v ":$" | head -30
