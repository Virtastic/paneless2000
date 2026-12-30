#!/bin/bash
# meas.sh DIR REGEX [LINES] : compare DIR/NAME.png with the real picture named in round 10's pairs (its measure.py, nothing masked)
cd "$(dirname "$0")/.."; L=../../round10/look; P=/tmp/paneless-scratch/venv/bin/python; mkdir -p compare
cat pairs.tsv $L/pairs*.tsv | while IFS=$'\t' read -r a b m; do [[ $a =~ $2 ]] || continue; r=$b; [ -e "$r" ] || r=$L/$b
[ -e "$r" ] || r=$L/../../refs/$b.png; [ -e "$r" ] || r=$L/../../round4/refs/$b.png
[ -e "$1/$a.png" ] || { echo "$a: not captured"; continue; }
$P -I $L/tools/measure.py "$a" "$1/$a.png" "$r" --out compare $m | sed -n "1,${3:-1}p"; done
