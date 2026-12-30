#!/bin/bash
# winupdate test VM (VNC :29, 3 GB). ISO read-only; kernel booted directly with a persistent overlay on disk.raw
# (ext4, label casper-rw), so real updates have disk space. QMP + 9p share under /var/tmp/paneless-winupdate.
W=/var/tmp/paneless-winupdate
[ "$(free -m | awk '/^Mem/{print $7}')" -gt 6000 ] || { echo "not enough free memory"; exit 1; }
exec qemu-system-x86_64 -name paneless-winupdate -machine q35,accel=kvm -cpu host -smp 4 -m 3072 \
 -drive file=$HOME/Downloads/xubuntu-iso/xubuntu-26.04.1-paneless-pixelbook-amd64.iso,media=cdrom,readonly=on \
 -drive file=$W/disk.raw,format=raw,if=virtio,cache=unsafe \
 -kernel $W/boot/vmlinuz -initrd $W/boot/initrd \
 -append "layerfs-path=minimal.standard.paneless.live.squashfs hostname=WIN2K-PRO noprompt persistent quiet splash --- ${EXTRA_ARGS:-}" \
 -vga std -device qemu-xhci -device usb-tablet -device usb-kbd \
 -netdev user,id=n0 -device virtio-net-pci,netdev=n0,id=nic0 \
 -virtfs local,path=$W/share,mount_tag=s,security_model=none,id=s \
 -vnc 127.0.0.1:29 -qmp unix:$W/qmp.sock,server,nowait -display none
