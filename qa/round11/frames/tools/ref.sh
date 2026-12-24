#!/bin/bash
# ref.sh NAME : path of the real picture that belongs to a window in pairs*.tsv
cd "$(dirname "$0")/.."; b=$(cat pairs*.tsv | awk -F'\t' -v n="$1" '$1==n{print $2;exit}'); for d in ../../refs ../../round4/refs; do [ -e $d/$b.png ] && { echo $d/$b.png; exit; }; done; echo "$b"
