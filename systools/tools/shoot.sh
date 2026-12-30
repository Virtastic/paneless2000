#!/bin/bash
# shoot.sh <cmd> <out.png> <seconds> [autotest.py] [crop WxH+X+Y]
# Runs one command in the harness (tools/run.sh must be started), waits, screenshots the root window.
D=$(cd "$(dirname "$0")" && pwd)
AT=""; [ -n "$4" ] && [ "$4" != - ] && AT="PANELESS_SYSTOOLS_AUTOTEST=/tmp/sys-tools/autotest/$(basename $4) "
$D/run.sh cmd "pkill -f '[p]ython3 /tmp/sys/' ; sleep 0.3; ${AT}$1"
sleep "$3"
$D/run.sh shot "$2"
[ -n "$5" ] && magick "$2" -crop "$5" +repage "$2"
true
