#!/bin/bash
# rec.sh OUTDIR MS WxH+X+Y CMD...: film a part of the harness screen (film.c) while CMD runs; ms prints the time since the start
W=/var/tmp/paneless-tray/w; O=$1 T=$2 G=$3; shift 3; rm -rf "$O"; mkdir -p "$O"
IFS='x+' read -r w h x y <<<"$G"; export DISPLAY=$(cat $W/display); [ -x $W/film ] || gcc -O2 -o $W/film "$(dirname "$0")/film.c" -lX11 -lXext
$W/film "$O" $T $x $y $w $h 2>/dev/null & F=$!; T0=$(date +%s%N); export T0; ms() { echo "$1 $((($(date +%s%N) - T0) / 1000000))"; }; export -f ms
sleep .1; bash -c "$*"; wait $F
