#!/bin/bash
# $1=outdir $2=desc $3=scale $4=aa $5=hint
d=$1; mkdir -p $d
i=0
for t in "My Documents" "My Computer" "My Network" "Places" "Recycle Bin" "Internet" "Explorer" "Connect to" "the Internet" "12:12 PM"; do
  python3 "$(dirname "$0")/render_pango.py" "$d/$i.png" "$2" $3 "$t" ${4:-none} ${5:-full} >/dev/null; i=$((i+1))
done
