#!/bin/bash
# cmdrun.sh script.txt [settle] : runs cmdtest.py in the harness with a fake D: (tmpfs), prints the screen
O=/tmp/paneless-scratch/sh3/t-s3; cp "$1" $O/c1.txt; rm -f $O/c1.out
"$(dirname "$0")/run.sh" cmd 'unshare -rm bash /tmp/t/c1.sh > /tmp/t/c1.out 2>&1; echo "== done" >> /tmp/t/c1.out'
for i in $(seq 100); do grep -q "^== done" $O/c1.out 2>/dev/null && break; sleep 1; done; cat $O/c1.out
