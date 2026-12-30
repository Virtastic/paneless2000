#!/bin/bash
# smenv.sh "key=value ..." "Used/Item" ...: restart paneless-startmenu in the harness with these startmenu.conf keys and usage
O=/tmp/paneless-scratch/sh3; T=$O/t-${NAME:-s3}; R="$(dirname "$0")/run.sh"
mkdir -p $T/home/.config/paneless; { echo '[menu]'; tr ' ' '\n' <<<"$1"; } > $T/home/.config/paneless/startmenu.conf; shift
rm -f $T/home/.config/paneless/startmenu-usage.json
q=""; for a; do q+=" '$a'"; done
"$R" cmd "paneless-startmenu --quit; [ -n \"$q\" ] && python3 /tmp/fd/tools/sm_test.py $q; exec paneless-startmenu >/tmp/t/sm.log 2>&1"
sleep 3
