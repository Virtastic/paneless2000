#!/bin/bash
# Regenerate dlgbuttons/patches/*.patch from tools/edits.py against the current project tree.
set -e
H="$(cd "$(dirname "$0")/.." && pwd)"; P="$(dirname "$H")"
W=/tmp/paneless-scratch/dlgb/work; rm -rf $W; mkdir -p $W/a $W/b
FILES=(branding/rootfs/usr/local/bin/winver branding/rootfs/usr/local/bin/paneless-drive-properties
       startmenu/rootfs/usr/local/bin/paneless-startmenu everyday/rootfs/usr/local/bin/paneless-welcome
       explorer/rootfs/usr/lib/paneless-explorer/props.py)
for f in "${FILES[@]}"; do for s in a b; do mkdir -p "$W/$s/$(dirname $f)"; cp -p "$P/$f" "$W/$s/$f"; done; done
python3 "$H/tools/edits.py" $W/b
cd $W
for ws in branding startmenu everyday explorer; do
  diff -ruN a/$ws b/$ws > "$H/patches/$ws-dialog-caption.patch" || true
done
ls -l "$H/patches"
