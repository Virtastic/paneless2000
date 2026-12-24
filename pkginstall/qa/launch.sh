#!/bin/bash
# pkginstall test VM: q35 KVM OVMF, VNC :24, QMP + 9p under /var/tmp/ment2k-pkginstall. CDROM=0 boots the disk only.
W=/var/tmp/ment2k-pkginstall
CD=""; [ "${CDROM:-1}" = 1 ] && CD="-drive file=$HOME/Downloads/xubuntu-iso/xubuntu-26.04.1-ment2k-pixelbook-amd64.iso,media=cdrom,readonly=on"
exec qemu-system-x86_64 -name ment2k-pkginstall -machine q35,accel=kvm -cpu host -smp 4 -m 4096 \
 -drive if=pflash,format=raw,readonly=on,file=/usr/share/edk2/x64/OVMF_CODE.4m.fd \
 -drive if=pflash,format=raw,file=$W/OVMF_VARS.fd \
 -drive file=$W/disk.raw,format=raw,if=virtio $CD \
 -vga std -device qemu-xhci -device usb-tablet -device usb-kbd \
 -netdev user,id=n0 -device virtio-net-pci,netdev=n0 \
 -virtfs local,path=$W/share,mount_tag=s,security_model=none,id=s \
 -audiodev none,id=a0 -device ich9-intel-hda -device hda-output,audiodev=a0 \
 -vnc 127.0.0.1:24 -qmp unix:$W/qmp.sock,server,nowait -display none ${EXTRA:-}
