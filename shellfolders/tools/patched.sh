#!/bin/bash
# Lay our changed private copy (scratch sf/work/*/rootfs) and shellfolders/rootfs over each other as one overlay layer.
# usage: tools/patched.sh   -> prints the directory for PATCHED=
K=/tmp/paneless-scratch/sf; FD="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
O=$K/patched; rm -rf "$O"; mkdir -p "$O"
for r in "$K/work/rootfs" "$K"/work/*/rootfs "$FD/rootfs"; do [ -d "$r" ] && cp -a "$r/." "$O/"; done
find "$O" -name __pycache__ -prune -exec rm -rf {} +
echo "$O"
