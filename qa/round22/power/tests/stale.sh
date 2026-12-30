#!/bin/bash
# stale.sh MACHINE ENTRY: hibernate; another start changes drive C; then the normal start must refuse the picture
S=/tmp/paneless-scratch/r22-power; T=$S/vm/t.sh; M=$1
gone() { for k in $(seq 120); do pgrep -f "[w]2k-upd-$M -enable-kvm" >/dev/null || return; sleep .5; done; echo "did not turn off"; exit 1; }
off=$($T $M r "/usr/local/libexec/paneless-hibernate conf" 10 | grep -oE ' [0-9]+' | tail -n 1)
$T $M r "grub-editenv /boot/grub/grubenv set next_entry=$2; echo a > /root/before; cat /proc/sys/kernel/random/boot_id" 5
$T $M r "systemctl hibernate --no-block" 5 >/dev/null; gone; echo "after hibernating: $($S/sig.sh $M $off)"
$T $M start 103; gone; echo "after the other start: $($S/sig.sh $M $off)"
$T $M start 103; sleep 5; $T $M pic stale-$2 >/dev/null; $T $M up; $T $M r "cat /proc/sys/kernel/random/boot_id; cat /root/stale; cat /run/paneless-hibernate/lost; dmesg | grep -i 'paneless-hib\|EXT4-fs.*vda2'; uptime -p; touch /forcecheck; dumpe2fs -h /dev/vda2 2>/dev/null | grep -i 'state\|errors'" 10
echo "after the refusal: $($S/sig.sh $M $off)"
