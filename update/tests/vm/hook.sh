#!/bin/bash
# hook.sh NAME: root console on the serial port of a shut down test disk, written with debugfs (no root needed). Tests only.
V=${W:-/var/tmp/paneless-update}/vm; R=$V/$1.raw; T=$(mktemp -d)
O=$(sfdisk -d "$R" | sed -n 's/^.*start= *\([0-9]*\), size= *\([0-9]*\).*/\2 \1/p' | sort -n | tail -1 | cut -d' ' -f2); echo "root partition at sector $O"
printf '[Service]\nExecStart=\nExecStart=-/sbin/agetty --autologin root --noclear --keep-baud 115200 ttyS0 vt220\n' > "$T/a.conf"
{ echo "mkdir /etc/systemd/system/serial-getty@ttyS0.service.d"; echo "cd /etc/systemd/system/serial-getty@ttyS0.service.d"; echo "write $T/a.conf autologin.conf"
  echo "symlink /etc/systemd/system/multi-user.target.wants/serial-getty@ttyS0.service /usr/lib/systemd/system/serial-getty@.service"; } > "$T/cmd"
debugfs -w -f "$T/cmd" "$R?offset=$((O*512))" 2>&1 | tail -8; rm -r "$T"
