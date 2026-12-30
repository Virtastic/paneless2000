#!/bin/bash
# meas.sh PAIRS OURSDIR [regex] : one line per window
cd "$(dirname "$0")/.."; P=/tmp/paneless-scratch/venv/bin/python; mkdir -p compare
while IFS=$'\t' read -r a b m; do [[ $a =~ ${3:-.} ]] || continue; r=../../refs/$b.png; [ -e "$r" ] || r=../../round4/refs/$b.png; [ -e "$r" ] || r=$b
[ -e "$2/$a.png" ] || { echo "$a: not captured"; continue; }
$P tools/measure.py "$a" "$2/$a.png" "$r" --out compare $m | sed -n "1,${4:-1}p"; done < "$1"
