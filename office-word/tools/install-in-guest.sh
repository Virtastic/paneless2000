#!/bin/bash
# run as xubuntu in the guest: install office/ (if staged) + office-word/ rootfs, reset LO profile
set -e
[ -d /mnt/s/office-rootfs ] && sudo cp -a --no-preserve=ownership /mnt/s/office-rootfs/. / || true
sudo cp -a --no-preserve=ownership /mnt/s/rootfs/. /
pkill -f soffice.bin || true; sleep 1
rm -rf ~/.config/libreoffice
echo installed
