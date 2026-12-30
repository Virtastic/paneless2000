#!/bin/bash
# usage: shoot.sh THEME OUT.png [crop WxH] -- command args...
# Runs one app on the Xvfb display :91 with an isolated XDG config, screenshots it, kills it.
SP=/tmp/paneless-scratch
THEME=$1; OUT=$2; shift 2
[ "$1" = "--" ] && shift
export DISPLAY=:91 XDG_DATA_DIRS=$SP/share:/usr/share XDG_CONFIG_HOME=$SP/xdgconf GTK_THEME=$THEME \
       GSETTINGS_BACKEND=memory NO_AT_BRIDGE=1 GTK_A11Y=none GDK_BACKEND=x11 LIBGL_ALWAYS_SOFTWARE=1 GSK_RENDERER=${GSK_RENDERER:-gl}
"$@" > $SP/shots/last.log 2>&1 &
PID=$!
sleep ${DELAY:-3}
[ -n "$XDO" ] && eval "$XDO" && sleep 1
$SP/venv/bin/python -c "
from PIL import ImageGrab; import sys
im = ImageGrab.grab(xdisplay=':91')
bb = im.convert('RGB').point(lambda v: 0 if v==0 else 255).getbbox()
im = im.crop(bb) if bb else im
im.save(sys.argv[1])" "$OUT"
kill $PID 2>/dev/null; sleep 0.3; kill -9 $PID 2>/dev/null
grep -v '^$' $SP/shots/last.log | sort | uniq -c | sort -rn | head -${LOGN:-15}
