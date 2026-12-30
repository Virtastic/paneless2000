#!/bin/bash
# restart the harness with current files and bring the flow to the stand-in window (welcome page > Next)
cd "$(dirname "${BASH_SOURCE[0]}")/.."; tools/mktop.sh; tools/run.sh start; T=/tmp/paneless-scratch/i3/h-$NAME; rm -f $T/standin.log; sleep ${SETTLE:-3}
tools/run.sh cmd "${PRE:-} paneless-setup"; sleep ${W1:-4}; tools/run.sh x xdotool key Return; sleep ${W2:-7}
