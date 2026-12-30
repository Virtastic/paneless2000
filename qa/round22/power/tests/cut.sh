#!/bin/bash
# cut.sh MACHINE write|read SECONDS...: pull the plug SECONDS after hibernating / starting began
S=/tmp/paneless-scratch/r22-power; T=$S/vm/t.sh; M=$1; W=$2; shift 2
off=$($T $M r "/usr/local/libexec/paneless-hibernate conf" 10 | grep -oE ' [0-9]+' | tail -n 1)
id() { $T $M r "cat /proc/sys/kernel/random/boot_id" 10 | tr -d '\r' | grep -oE '[0-9a-f]{8}-[0-9a-f-]{27}' | head -n 1; }
for d; do
  $T $M r "mkdir -p /mnt/r; mountpoint -q /mnt/r || mount -t tmpfs -o size=1000m t /mnt/r; head -c 700M /dev/urandom > /mnt/r/x; dmesg -C" 30 >/dev/null; a=$(id)
  $T $M r "systemctl hibernate --no-block" 5 >/dev/null
  if [ $W = write ]; then sleep $d; pgrep -f "[w]2k-upd-$M -enable-kvm" >/dev/null && x=on || x=off; $T $M kill >/dev/null
  else for k in $(seq 120); do pgrep -f "[w]2k-upd-$M -enable-kvm" >/dev/null || break; sleep .5; done; $T $M start 103; sleep $d; $T $M pic cut$d >/dev/null; $T $M kill >/dev/null; x=reading; fi
  s=$($S/sig.sh $M $off | cut -c1-10); $T $M start 103; sleep $([ $W = read ] && echo 46 || echo 9); u=$($T $M up); b=$(id)
  echo "$W $d ($x): header '$s', $u, $([ "$a" = "$b" ] && echo resumed || echo new start); $($T $M r "cat /run/paneless-hibernate/lost; dmesg | grep -ci 'EXT4-fs error'; journalctl -b --no-pager -o cat -u systemd-fsck-root | tail -n 1; systemctl --failed --no-legend | cut -c1-60" 10 | tr '\n' ' ')"
done
