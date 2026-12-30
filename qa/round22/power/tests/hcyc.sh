#!/bin/bash
# hcyc.sh NAME DISPLAY ROUNDS FRESH : hibernate again and again; FRESH=1: a real restart and log on before each
T=/tmp/paneless-scratch/vmx/t.sh; N=$1; D=$2; export MEM=2560; K=/tmp/paneless-scratch/hib-$N.kern
boot() { $T $N start $D -serial file:$K; }
id() { $T $N r 'cat /proc/sys/kernel/random/boot_id' 10 2>/dev/null | grep -oE '[0-9a-f]{8}-[0-9a-f-]{27}' | head -n 1; }
logon() { $T $N up >/dev/null; sleep 5; $T $N key shift; sleep 1; $T $N type "$(head -1 /tmp/paneless-scratch/testpw)"; $T $N key ret; sleep 40; $T $N key esc; $T $N r 'echo 1 > /sys/power/pm_debug_messages; echo 1 > /sys/power/pm_print_times; echo 8 > /proc/sys/kernel/printk' 5 >/dev/null; }
on() { pgrep -f "[w]2k-upd-$N -enable-kvm" >/dev/null; }
boot; logon
for i in $(seq $3); do
  a=$(id); t0=$(date +%s); $T $N r 'systemctl hibernate --no-block' 5 >/dev/null 2>&1
  for k in $(seq 180); do on || break; sleep .5; done
  on && { echo "$i: STUCK"; $T $N pic stuck; exit 1; }
  t1=$(date +%s); sleep 1; cp $K $K.last; boot; $T $N up >/dev/null; b=$(id)
  [ -n "$a" ] && [ "$a" = "$b" ] && echo "$i: resumed, off after $((t1-t0)) s" || echo "$i: LOST ($a / $b)"
  sleep 3; [ "$4" = 1 ] && { $T $N r 'sync; systemctl reboot --no-block' 5 >/dev/null; sleep 20; logon; }
done
