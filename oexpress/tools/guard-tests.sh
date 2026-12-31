#!/bin/sh
# Start guard of Outlook Express, tried with real kills. Run as root in a TEST MACHINE only (user "test", asowner from update/tests/vm): it ends Thunderbird again and again.
P=$(ls -d /home/test/.thunderbird/*esr)/prefs.js; X=${XS:-4}
pids() { pgrep -f '^(/opt/thunderbird/)?thunderbird(-bin)?( |$)'; }
run() { rm -f /tmp/oe.dbg; (asowner "XDG_SESSION_ID=$X PANELESS_OE_DEBUG=/tmp/oe.dbg $ENVX thunderbird" >/dev/null 2>&1 &); }
end() { k=$1; for p in $(pids); do kill -$k $p 2>/dev/null; done; for i in $(seq 40); do pids >/dev/null || break; sleep .25; done; }
st() { look=ours; [ -s /tmp/oe.dbg ] && ! grep -q "^paneless-oe: module" /tmp/oe.dbg && look=plain; grep -q "PLAIN LOOK" /tmp/oe.dbg 2>/dev/null && look="switched to plain while running"; [ -s /tmp/oe.dbg ] || look="no start"; echo "$1: $look | $(grep -o 'guard\.[a-z]*", [^)]*' $P | grep -v 'build\|session' | tr -d '"' | tr '\n' ' ')$(grep -c 'plainFor\|oe.starts' $P) old | $(grep -h 'self-check\|plain look\|PLAIN' /tmp/oe.dbg 2>/dev/null | tail -1)"; }
go() { run; sleep $2; end $3; st "$1"; }       # name, seconds, signal
wipe() { sed -i '/paneless.oe.\(guard\|plainFor\|starts\|fails\)/d' $P; }
old() { sed -i -E "s/(guard.began\", )[0-9]+/\1$(( $(date +%s) - $1 ))/" $P; }       # the last start was $1 seconds ago
echo "- ended from outside, started again at once"; for s in 1.5 2.5 3; do go "TERM $s" $s TERM; done; go "then healthy" 13 TERM
wipe; echo "- crash"; go "SEGV" 3 SEGV; go "SEGV" 3 SEGV; go "one plain" 7 TERM; go "ours again: healthy" 13 TERM
wipe; echo "- hang ended by End Task (start lies 60 s back)"; go "KILL" 3 KILL; old 60; go "KILL" 3 KILL; old 60; go "one plain" 7 TERM
echo "- always cut at once: seventh start"; wipe; for i in 1 2 3 4 5 6 7; do go "$i" 2 KILL; done
find /home/test/.thunderbird -name "*.dmp" -o -name "*.extra" | xargs -d "\n" rm -f
wipe; echo "- power cut each time: new session"; for i in 1 2 3; do X=9$i; go "cut $i" 2 KILL; old 600; done; X=4; go "then healthy" 13 TERM
echo "- broken core (syntax error)"; O=/usr/share/paneless/oe/oe.sys.mjs; cp -p $O /root/oe.bak; echo "}}}" >> $O; wipe; go "1" 6 KILL; old 60; go "2" 6 KILL; old 60; go "3 plain" 6 TERM; go "4 ours again" 6 KILL; old 60; go "5 plain" 6 TERM; go "6 plain" 6 TERM; cp -p /root/oe.bak $O
S=$(grep -o "guard.since\", [0-9]*" $P | grep -o "[0-9]*$"); sed -i "s/guard.since\", [0-9]*/guard.since\", $((S-90000))/" $P; go "7 repaired, a day later" 13 TERM
