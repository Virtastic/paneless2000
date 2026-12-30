#!/bin/bash
# cyc.sh MACHINE N : hibernate, wait for power off, start, wait until the same boot id answers
P=/path/to/paneless2000
T=/tmp/paneless-scratch/r22-power/vm/t.sh; M=$1; export MEM=${MEM:-2560}
for i in $(seq ${2:-1}); do
  a=$($T $M r "cat /proc/sys/kernel/random/boot_id" 10 | tr -d '\r' | grep -oE '[0-9a-f]{8}-[0-9a-f-]{27}' | head -n 1)
  t0=$(date +%s); $T $M r "systemctl hibernate --no-block" 5 >/dev/null 2>&1
  (sleep ${SHOT:-2.5}; $T $M pic hib$i >/dev/null 2>&1) &
  for k in $(seq 120); do pgrep -f "[w]2k-upd-$M -enable-kvm" >/dev/null || break; sleep .5; done
  pgrep -f "[w]2k-upd-$M -enable-kvm" >/dev/null && { echo "$i: did not turn off"; $T $M pic stuck; exit 1; }
  t1=$(date +%s); wait; sleep 1; /tmp/paneless-scratch/r22-power/start.sh $M
  for s in 1 2 3 4 5 6 7 8 9; do sleep .5; $T $M pic res$i-$s >/dev/null 2>&1; done
  $T $M up >/dev/null; t2=$(date +%s)
  b=$($T $M r "cat /proc/sys/kernel/random/boot_id" 10 | tr -d '\r' | grep -oE '[0-9a-f]{8}-[0-9a-f-]{27}' | head -n 1)
  [ -n "$a" ] && [ "$a" = "$b" ] && echo "$i: resumed, off after $((t1-t0)) s, back after $((t2-t1)) s" || { echo "$i: LOST ($a / $b)"; exit 1; }
  [ -n "$CHK" ] && $T $M r "bash /root/chk.sh" 40 | tail -n 1
  sleep ${GAP:-3}
done
