#!/bin/bash
# office-word QA VM: live ISO (read-only), 2400x1600 EDID (session picks 2x), VNC :26, QMP + 9p under /var/tmp/paneless-office-word
V=/var/tmp/paneless-office-word
exec qemu-system-x86_64 -name paneless-office-word -machine q35,accel=kvm -cpu host -smp 2 -m 3072 \
 -drive if=pflash,format=raw,readonly=on,file=/usr/share/edk2/x64/OVMF_CODE.4m.fd \
 -drive if=pflash,format=raw,file=$V/OVMF_VARS.fd \
 -drive file=$HOME/Downloads/xubuntu-iso/xubuntu-26.04.1-paneless-pixelbook-amd64.iso,media=cdrom,readonly=on \
 -vga none -device VGA,xres=2400,yres=1600,vgamem_mb=64,edid=on -device qemu-xhci -device usb-tablet -device usb-kbd \
 -netdev user,id=n0 -device virtio-net-pci,netdev=n0 \
 -virtfs local,path=$V/share,mount_tag=s,security_model=none,id=s \
 -audiodev none,id=a0 -device ich9-intel-hda -device hda-output,audiodev=a0 \
 -vnc 127.0.0.1:26 -qmp unix:$V/qmp.sock,server,nowait -display none
