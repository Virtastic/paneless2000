#!/bin/bash
# qa_cmp.sh NAME "TITLE" REF [qa_shot options] -- paneless-cpl2 ARGS
# -> screenshots/compare-NAME.png (ours | real), via qa_shot.py + apps/tools/make_compare.py
set -e
H=$(cd "$(dirname "$0")/.." && pwd)
PY=/tmp/paneless-scratch/venv/bin/python
name=$1 title=$2 ref=$3; shift 3
mkdir -p "$H/screenshots/ours"
$PY "$H/tools/qa_shot.py" "$H/screenshots/ours/$name.png" "$title" "$@" | grep -v '^$' | tail -4
$PY -I "$H/../apps/tools/make_compare.py" "$H/screenshots/compare-$name.png" "$H/screenshots/ours/$name.png" "$H/refs/$ref" "${ref%.*}" >/dev/null
