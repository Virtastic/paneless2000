#!/bin/bash
# Excel QA VM: VNC :27. XRES/YRES env (default 1200x800 = 1x; 2400x1600 = 2x)
D=/var/tmp/paneless-office-excel
exec qemu-system-x86_64 -name paneless-office-excel -machine q35,accel=kvm -cpu host -smp 4 -m 3072 \
 -drive if=pflash,format=raw,readonly=on,file=/usr/share/edk2/x64/OVMF_CODE.4m.fd \
 -drive if=pflash,format=raw,file=$D/OVMF_VARS.fd \
 -drive file=$HOME/Downloads/xubuntu-iso/xubuntu-26.04.1-paneless-pixelbook-amd64.iso,media=cdrom,readonly=on \
 -vga none -device VGA,xres=${XRES:-1200},yres=${YRES:-800},vgamem_mb=64,edid=on -device qemu-xhci -device usb-tablet -device usb-kbd \
 -netdev user,id=n0 -device virtio-net-pci,netdev=n0 \
 -virtfs local,path=$D/share,mount_tag=s,security_model=none,id=s \
 -audiodev none,id=a0 -device ich9-intel-hda -device hda-output,audiodev=a0 \
 -vnc 127.0.0.1:27 -qmp unix:$D/qmp.sock,server,nowait -display none
