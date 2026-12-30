#!/bin/bash
# push.sh : packs the changed files the way the build lays them out (all modules on /) for the test machine
cd "$(dirname "$0")/.."; O=/tmp/paneless-scratch/r11-frames; rm -rf "$O/stage"; mkdir -p "$O/stage"
for m in rootfs/*/rootfs rootfs/rootfs rootfs/*/firefox/rootfs; do [ -d "$m" ] && cp -a "$m/." "$O/stage/"; done; tar -C "$O/stage" --owner=0 --group=0 -czf "$O/www/look.tgz" .; ls -la "$O/www/look.tgz"
