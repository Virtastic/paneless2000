#!/bin/bash
# inside the harness: end the programs under test (they run as python3 /usr/local/bin/... or .../w2k/...), nothing else
for d in /proc/[0-9]*; do
  a=$(tr '\0' ' ' < $d/cmdline 2>/dev/null)
  case "$a" in *python3*" /usr/local/bin/"*|*python3*"/paneless-filedlg"*) kill ${d#/proc/} 2>/dev/null;; esac
done
sleep .3
