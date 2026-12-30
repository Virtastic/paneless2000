#!/bin/bash
# fresh start with the test account: tools/tb-up.sh [scale]
cd "$(dirname "$0")/.."; export APP=tb; tools/run.sh start $1 </dev/null 2>&1 | head -1; sleep 2; tools/run.sh js 'await sleep(1500); await closeAll();' >/dev/null; tools/run.sh jsf tools/tb-setup.js "Example Mail" 2 | cut -c1-60; grep -n ERR /var/tmp/paneless-oesweep/run-${NAME:-tb}/oe.log
