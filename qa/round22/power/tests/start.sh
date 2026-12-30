#!/bin/bash
# start.sh MACHINE [sec]: start, waiting until this computer has enough memory free
T=/tmp/paneless-scratch/r22-power/vm/t.sh
for i in $(seq 180); do $T $1 start 103 2>&1 | grep -q "not started" || exit 0; sleep 3; done; echo "no memory"; exit 1
