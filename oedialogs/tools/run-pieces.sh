#!/bin/bash
# starts Outlook Express once per left-out piece and lists what every command opens
cd "$(dirname "$0")"; W=/var/tmp/paneless-oedialogs
for m in none 52-folders 54-rules 55-options 60-addressbook 65-more 70-identities; do
  rm -rf $W/tree2; bash mktree.sh $W/tree2 >/dev/null; [ $m = none ] || rm $W/tree2/usr/share/paneless/oe/modules/$m.sys.mjs
  ./run.sh stop; TREE=$W/tree2 TBARGS="-P default-esr" ./run.sh start 1 >/dev/null; sleep 3; ./run.sh jsf t-more.js account >/dev/null; echo "=== without $m"; ./run.sh jsf t-pieces.js; grep -i "error\|failed\|not load" $W/run-dlg/oe.log | cut -c1-200 | head -4
done; ./run.sh stop; rm -rf $W/tree2
