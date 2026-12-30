#!/bin/bash
# install.sh NAME DISPLAY ISO: whole installation by the wizard on a fresh 40 GB disk ($W/vm/NAME.raw), user "test".
# Adapted from the main session's fullinst12.sh. Password of the test user: $W/testpw (random, stays on this PC).
W=${W:-/var/tmp/paneless-update}; H=$(cd "$(dirname "$0")" && pwd); N=$1; D=$2; I=$3; S=$W/shots/$N; mkdir -p "$S"
[ -s $W/testpw ] || { (umask 077; tr -dc 'a-z0-9' </dev/urandom | head -c 12 > $W/testpw); }
PW=$(head -1 $W/testpw); p() { python3 -I "$H/qmp.py" "$W/vm/$N.qmp" "$@"; }
[ -e "$W/vm/$N.raw" ] || truncate -s 40G "$W/vm/$N.raw"
CD=$I "$H/vm.sh" "$N" "$D" & Q=$!
sleep 175; p shot $S/1.png; p click 870 236; sleep 2; p dclick 46 405; sleep 12; p shot $S/2.png
for i in 1 2 3; do p key alt n; sleep 4; done; p type test; sleep 1; p shot $S/3.png; p key alt n; sleep 4; p type "$PW"; p key tab; p type "$PW"; sleep 1; p key alt n; sleep 4; p shot $S/4.png
p key alt n; sleep 4; p key alt n; sleep 4; p shot $S/5.png; p key alt i; t=$(date +%s)
while :; do sleep 30; p shot $S/6.png >/dev/null; "$H/finished.py" $S/6.png && break; [ $(( $(date +%s)-t )) -gt 2400 ] && { echo "no Finish page"; exit 1; }; done
echo "installed in $(( $(date +%s)-t )) s"; sleep 3; p shot $S/6.png; p click 757 565; sleep 110; p shot $S/7.png; p type "$PW\n"; sleep 45; p shot $S/8.png
echo "logged on, VM pid $Q"; wait $Q
