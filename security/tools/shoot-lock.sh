#!/bin/bash
# lock screens (no WM, like the greeter's X server)
for s in locked unlock error; do
  python3 $PANELESS_SECURITY_LIB/lockscreen.py --mock --screen $s >$E/lock-$s.log 2>&1 &
  P=$!; sleep 2.5
  import -window root $SEC/screenshots/lock-$s.png
  kill $P; sleep 0.3
done
grep -v -i "theme pars" $E/lock-*.log | grep -v ":$" | head -20
