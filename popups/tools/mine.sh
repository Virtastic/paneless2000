#!/bin/bash
# list processes that belong to THIS harness: their mount table or command line names popups/run-* or popups/tools (nobody else's)
for p in /proc/[0-9]*; do n=${p#/proc/}; [ $n = $$ ] && continue
  if grep -qsE 'popups/(run-|tools)' $p/mountinfo || tr '\0' ' ' < $p/cmdline 2>/dev/null | grep -qE 'scratchpad/popups/run-|popups/tools/(run|session|mock|cycle)'; then
    echo "$n $(ps -o ppid=,etimes=,pcpu= -p $n) $(readlink $p/cwd) :: $(tr '\0' ' ' < $p/cmdline | cut -c1-110)"; fi; done 2>/dev/null
