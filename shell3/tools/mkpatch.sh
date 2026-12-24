#!/bin/bash
# mkpatch.sh NN-name.patch <tree path>...: diff base -> work for these files; then dry-run it against the current tree
FD="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; P="$(dirname "$FD")"; out="$FD/patches/$1"; shift; : > "$out"
cd "$FD"; for f; do diff -u --label "a/$f" --label "b/$f" "base/$f" "work/$f" >> "$out"; done
cd "$P" && patch -p1 --dry-run < "$out"
