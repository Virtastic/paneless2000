#!/bin/bash
# mine.sh: PIDs of processes of THIS harness (its private runtime dir and its /p/tray mount), one per line with the command
for p in /proc/[0-9]*; do { tr '\0' '\n' < $p/environ | grep -qx XDG_RUNTIME_DIR=/w/rt && [ "$(stat -c %d:%i $p/root/w/hw.json)" = "$(stat -c %d:%i /var/tmp/paneless-tray/w/hw.json)" ] && echo "${p#/proc/} $(tr '\0' ' ' < $p/cmdline | cut -c1-100)"; } 2>/dev/null; done; true
