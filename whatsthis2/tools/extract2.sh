#!/bin/bash
# extract2.sh: rebuild whatsthis2/src and regitems.json. Needs whatsthis/src (its extract.sh: CD ISO, shell32.dll,
# decoded shell.hlp/windows.hlp). Adds MYDOCS.DL_ from the same CD. Untrusted data: parsed only, never executed.
set -e
W2="$(cd "$(dirname "$0")/.." && pwd)"; P="$(dirname "$W2")"; WS=$P/whatsthis/src
mkdir -p $W2/src/cdfiles $W2/src/exp
(cd $W2/src/cdfiles && 7z e -y $WS/iso/win2k-full.iso I386/MYDOCS.DL_ >/dev/null && sha256sum -c ../cd-files.SHA256SUMS)
cabextract -q -f -d $W2/src/exp $W2/src/cdfiles/MYDOCS.DL_
python3 -I $W2/tools/build2.py $WS $W2/src $W2/rootfs/usr/share/paneless/whatsthis/regitems.json $W2/data/regitems-full.json
