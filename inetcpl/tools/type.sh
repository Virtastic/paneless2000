#!/bin/bash
# replace the text in the focused box
D="$(dirname "$0")"; "$D/run.sh" x xdotool key ctrl+a; sleep 0.1; "$D/run.sh" x xdotool type --delay 15 "$1"; sleep 0.2
