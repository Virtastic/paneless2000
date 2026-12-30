#!/bin/bash
# rebuild the tree of APP and start again (the shared sheets of Outlook Express come from the OE half: patches 10-14)
FD="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; W=/var/tmp/paneless-oesweep; "$FD/tools/mktree.sh"
[ "$APP" = ff ] && cp -a $W/cur-tb/usr/share/paneless/oe/skin/. $W/cur-ff/usr/share/paneless/oe/skin/
"$FD/tools/run.sh" start $1 >/dev/null
