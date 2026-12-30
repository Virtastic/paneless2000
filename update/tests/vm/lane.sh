#!/bin/bash
# lane.sh DISPLAY BASE REF name:percent:power|kill:what:later ...  one cut.sh after another; results in $W/cuts/NAME.txt
H=$(cd "$(dirname "$0")" && pwd); export W=${W:-/var/tmp/paneless-update}; D=$1 B=$2; export REF=$W/snap/$3; shift 3; mkdir -p "$W/cuts"
for x in "$@"; do IFS=: read -r n p m a l <<< "$x"; "$H/cut.sh" "$B" "$n" "$D" "$p" "${m:-power}" "${a:-start archive}" "${l:-0}" > "$W/cuts/$n.txt" 2>&1; done
