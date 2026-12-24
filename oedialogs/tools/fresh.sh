#!/bin/bash
# a new Outlook Express with the current files and one test account, all dialogs closed: fresh.sh [scale]
cd "$(dirname "$0")"; bash mktree.sh >/dev/null; ./run.sh stop; TBARGS="${TBARGS--P default-esr}" ./run.sh start ${1:-1}; sleep 3
./run.sh js 'await closeAll(); await sleep(1500); await closeAll(); return 1' >/dev/null; ./run.sh jsf t-more.js account >/dev/null
