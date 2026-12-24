#!/bin/bash
# rebuild the tree of APP and start again (the shared sheets of Outlook Express come from the OE half: patches 10-14)
FD="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; W=/var/tmp/ment2k-oesweep; "$FD/tools/mktree.sh"
[ "$APP" = ff ] && cp -a $W/cur-tb/usr/share/ment2k/oe/skin/. $W/cur-ff/usr/share/ment2k/oe/skin/
"$FD/tools/run.sh" start $1 >/dev/null
