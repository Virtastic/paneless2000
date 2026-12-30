#!/bin/bash
# pw.sh FILE [tab]: types the first line of FILE and Enter (or Tab) into the test machine; the text is on no command line and on no screen
cd "$(dirname "$0")/../../../.."
python3 -I - "$1" "$2" <<'P'
import sys, runpy
t = open(sys.argv[1]).readline().strip()
sys.argv = ['qmp.py', '/var/tmp/paneless-winapps/vm/r13-admin.qmp', 'type', t + ('\t' if sys.argv[2] else '\\n')]
runpy.run_path('update/tests/vm/qmp.py', run_name='__main__')
P
