#!/bin/bash
# twins.sh: Outlook Express and Internet Explorer lie twice in the project (build.sh compares them): makes the second copies here
cd "$(dirname "$0")/rootfs" || exit 1; P=../../../..
(cd rootfs && find usr/share/paneless/oe usr/share/paneless/ie5 -type f) | while read -r f; do for d in oexpress oedialogs oesweep; do
  if [ -e "$P/$d/rootfs/$f" ]; then mkdir -p "$(dirname "$d/rootfs/$f")"; cp -a "rootfs/$f" "$d/rootfs/$f"; echo "$d/$f"; fi; done; done
