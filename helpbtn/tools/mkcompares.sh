#!/bin/bash
# mkcompares.sh: screenshots/compare-*.png (before | ours | real) from screenshots/{before,ours} + refs/
H="$(cd "$(dirname "$0")/.." && pwd)"; S=/tmp/paneless-scratch
C() { bwrap --ro-bind $S/tf/full / --dev /dev --proc /proc --tmpfs /tmp --ro-bind $H /tmp/h --bind $H/screenshots /tmp/h/screenshots \
      python3 /tmp/h/tools/compare.py /tmp/h/screenshots/compare-$1.png /tmp/h/screenshots/before/$1.png /tmp/h/screenshots/ours/$1.png /tmp/h/refs/$2 "$3"; }
C display gbg-display.png "Display Properties"
C power gbg-power-1-1.png "Power Options"
C timedate gbg-timedate-1-1.png "Date/Time"
C run gbg-run.png "Run"
C taskbar sams-taskbar-general.jpg "Taskbar and Start Menu"
C folderoptions sams-folderoptions-general.jpg "Folder Options"
C driveprops gbg-power-1-1.png "(property-sheet caption)"
C fileprops gbg-display.png "(property-sheet caption)"
