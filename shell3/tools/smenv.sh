#!/bin/bash
# smenv.sh "key=value ..." "Used/Item" ...: restart ment2k-startmenu in the harness with these startmenu.conf keys and usage
O=/tmp/ment2k-scratch/sh3; T=$O/t-${NAME:-s3}; R="$(dirname "$0")/run.sh"
mkdir -p $T/home/.config/ment2k; { echo '[menu]'; tr ' ' '\n' <<<"$1"; } > $T/home/.config/ment2k/startmenu.conf; shift
rm -f $T/home/.config/ment2k/startmenu-usage.json
q=""; for a; do q+=" '$a'"; done
"$R" cmd "ment2k-startmenu --quit; [ -n \"$q\" ] && python3 /tmp/fd/tools/sm_test.py $q; exec ment2k-startmenu >/tmp/t/sm.log 2>&1"
sleep 3
