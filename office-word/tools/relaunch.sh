#!/bin/bash
# guest: reinstall office-word rootfs, reset LO profile, start Word. arg1 = GDK scale (1|2)
sc=${1:-1}
sudo cp -a --no-preserve=ownership /mnt/s/rootfs/. /
pkill -f soffice.bin; sleep 2; rm -rf ~/.config/libreoffice
export GDK_SCALE=$sc
(setsid paneless-office word > /tmp/word.log 2>&1 &)
echo relaunched scale=$sc
