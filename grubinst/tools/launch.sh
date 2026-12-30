#!/bin/bash
# grubinst VM: q35 KVM OVMF (private VARS), VNC :17, QMP + 9p under /var/tmp/paneless-grubinst. CDROM=0 boots without the ISO.
V=/var/tmp/paneless-grubinst
CD=""; [ "${CDROM:-1}" = 1 ] && CD="-drive file=$HOME/Downloads/xubuntu-iso/xubuntu-26.04.1-paneless-pixelbook-amd64.iso,media=cdrom,readonly=on"
exec qemu-system-x86_64 -name paneless-grubinst -machine q35,accel=kvm -cpu host -smp 4 -m 3072 \
 -drive if=pflash,format=raw,readonly=on,file=/usr/share/edk2/x64/OVMF_CODE.4m.fd \
 -drive if=pflash,format=raw,file=$V/OVMF_VARS.fd \
 -drive file=$V/disk.raw,format=raw,if=virtio $CD \
 -vga std -device qemu-xhci -device usb-tablet -device usb-kbd \
 -netdev user,id=n0 -device virtio-net-pci,netdev=n0 \
 -virtfs local,path=$V/share,mount_tag=s,security_model=none,id=s \
 -audiodev none,id=a0 -device ich9-intel-hda -device hda-output,audiodev=a0 \
 -serial file:$V/serial.log \
 -vnc 127.0.0.1:17 -qmp unix:$V/qmp.sock,server,nowait -display none ${EXTRA:-}
