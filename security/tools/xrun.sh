#!/bin/bash
# xrun.sh WxH -- starts Xvfb :94 + marco, runs the rest of the args (bash -c), then cleans up.
G=$1; shift
source "$(dirname "$0")/testenv.sh"
Xvfb :94 -screen 0 ${G}x24 -nolisten tcp >/dev/null 2>&1 & XP=$!
sleep 1
xsetroot -solid '#3a6ea5' 2>/dev/null
[ -n "${NOWM:-}" ] || { $U/usr/bin/marco --no-composite --replace >$E/marco.log 2>&1 & MP=$!; sleep 1.5; }
bash -c "$*"
rc=$?
kill ${MP:-} $XP 2>/dev/null; wait 2>/dev/null
exit $rc
