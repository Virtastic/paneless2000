#!/bin/bash
# push.sh : my changed files, laid out as the build does (all modules on /), as t.tgz for the test machine
cd "$(dirname "$0")/.."; O=/tmp/paneless-scratch/r11-tools/www; rm -rf "$O/stage"; mkdir -p "$O/stage"
for m in rootfs/*/rootfs; do cp -a "$m/." "$O/stage/"; done; tar -C "$O/stage" --owner=0 --group=0 -czf "$O/t.tgz" .
