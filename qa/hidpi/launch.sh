#!/bin/bash
# HiDPI QA VM: q35 KVM OVMF, live ISO, std VGA at 2400x1600 (EDID), VNC :10, QMP + 9p under /var/tmp/paneless-qa-hidpi
exec qemu-system-x86_64 -name paneless-qa-hidpi -machine q35,accel=kvm -cpu host -smp 4 -m 4096 \
 -drive if=pflash,format=raw,readonly=on,file=/usr/share/edk2/x64/OVMF_CODE.4m.fd \
 -drive if=pflash,format=raw,file=/var/tmp/paneless-qa-hidpi/OVMF_VARS.fd \
 -drive file=$HOME/Downloads/xubuntu-iso/xubuntu-26.04.1-paneless-pixelbook-amd64.iso,media=cdrom,readonly=on \
 -vga none -device VGA,xres=2400,yres=1600,vgamem_mb=64,edid=on -device qemu-xhci -device usb-tablet -device usb-kbd \
 -netdev user,id=n0 -device virtio-net-pci,netdev=n0 \
 -virtfs local,path=/var/tmp/paneless-qa-hidpi/share,mount_tag=s,security_model=none,id=s \
 -audiodev none,id=a0 -device ich9-intel-hda -device hda-output,audiodev=a0 \
 -vnc 127.0.0.1:10 -qmp unix:/var/tmp/paneless-qa-hidpi/qmp.sock,server,nowait -display none ${EXTRA:-}
