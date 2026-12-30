#!/bin/bash
# meas.sh OURSDIR [regex] [lines]: one line per window of pairs.tsv, with round 10's measure.py (compare/ gets the pictures)
cd "$(dirname "$0")/.."; P=/tmp/paneless-scratch/venv/bin/python; L=../../round10/look
while IFS=$'\t' read -r a b m; do [[ $a =~ ${2:-.} ]] || continue; r=../../refs/$b.png; [ -e "$r" ] || r=../../round4/refs/$b.png; [ -e "$r" ] || r=$b
[ -e "$1/$a.png" ] || { echo "$a: not captured"; continue; }
MEAS_LABEL="${LABEL:-ours}" $P $L/tools/measure.py "$a" "$1/$a.png" "$r" --out ${CMP:-compare} $m | sed -n "1,${3:-1}p"; done < pairs.tsv
