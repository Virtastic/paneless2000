#!/bin/bash
# Regenerate helpbtn/patches/*.patch from tools/edits.py against the current project tree.
set -e
H="$(cd "$(dirname "$0")/.." && pwd)"; P="$(dirname "$H")"
W=/tmp/ment2k-scratch/hb/work; rm -rf $W; mkdir -p $W/a $W/b "$H/patches"
FILES=(apps/rootfs/usr/local/bin/ment2k-cpl cpl2/rootfs/usr/lib/ment2k/cpl2/w2kdlg.py
       startmenu/rootfs/usr/local/bin/ment2k-startmenu branding/rootfs/usr/local/bin/ment2k-drive-properties
       explorer/rootfs/usr/lib/ment2k-explorer/props.py rootfs/usr/share/glib-2.0/schemas/90_ment2k.gschema.override)
for f in "${FILES[@]}"; do for s in a b; do mkdir -p "$W/$s/$(dirname $f)"; cp -p "$P/$f" "$W/$s/$f"; done; done
python3 "$H/tools/edits.py" $W/b
cd $W
rm -f "$H"/patches/*.patch
for ws in apps cpl2 startmenu branding explorer rootfs; do
  diff -ruN a/$ws b/$ws > "$H/patches/$ws-helpbtn.patch" || true
done
ls -l "$H/patches"
