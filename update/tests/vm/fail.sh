#!/bin/bash
# fail.sh DISPLAY: a file that cannot be replaced (immutable). 1. at the desktop: everything is put back at once. 2. with a power cut before it: put back at the next start, and told at the logon
H=$(cd "$(dirname "$0")" && pwd); export W=${W:-/var/tmp/paneless-update}; F=/usr/local/bin/pixelbook-tablet
[ -n "${FILE:-}" ] && F=$FILE
PRE="chattr +i $F; lsattr $F" REF=$W/snap/used11.before "$H/cut.sh" used11 f1 "$1" none > "$W/cuts/f1.txt" 2>&1
PRE="chattr +i $F; lsattr $F" REF=$W/snap/used11.before KEEP=1 "$H/cut.sh" used11 f2 "$1" 31 power > "$W/cuts/f2.txt" 2>&1
