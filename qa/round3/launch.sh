#!/bin/bash
# QA round 3 VM: q35 KVM OVMF, live rc3 ISO, VNC :8, QMP + 9p under /var/tmp/paneless-qa3
exec qemu-system-x86_64 -name paneless-qa3 -machine q35,accel=kvm -cpu host -smp 4 -m 4096 \
 -drive if=pflash,format=raw,readonly=on,file=/usr/share/edk2/x64/OVMF_CODE.4m.fd \
 -drive if=pflash,format=raw,file=/path/to/paneless2000/qa/round3/OVMF_VARS.fd \
 -drive file=$HOME/Downloads/xubuntu-iso/xubuntu-26.04.1-paneless-pixelbook-amd64-rc3.iso,media=cdrom,readonly=on \
 -vga std -device qemu-xhci -device usb-tablet -device usb-kbd \
 -netdev user,id=n0 -device virtio-net-pci,netdev=n0 \
 -virtfs local,path=/var/tmp/paneless-qa3/share,mount_tag=s,security_model=none,id=s \
 -audiodev none,id=a0 -device ich9-intel-hda -device hda-output,audiodev=a0 \
 -vnc 127.0.0.1:8 -qmp unix:/var/tmp/paneless-qa3/qmp.sock,server,nowait -display none ${EXTRA:-}
