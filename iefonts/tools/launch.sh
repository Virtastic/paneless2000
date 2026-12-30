#!/bin/bash
# iefonts QA VM: q35 KVM OVMF, live ISO (read-only), VNC :18, QMP + 9p under /var/tmp/paneless-iefonts.
# RES=2400x1600 for the 2x test (default 1024x768).
RES=${RES:-1024x768}; X=${RES%x*}; Y=${RES#*x}
exec qemu-system-x86_64 -name paneless-iefonts -machine q35,accel=kvm -cpu host -smp 4 -m ${MEM:-3072} \
 -drive if=pflash,format=raw,readonly=on,file=/usr/share/edk2/x64/OVMF_CODE.4m.fd \
 -drive if=pflash,format=raw,file=/var/tmp/paneless-iefonts/OVMF_VARS.fd \
 -drive file=$HOME/Downloads/xubuntu-iso/xubuntu-26.04.1-paneless-pixelbook-amd64.iso,media=cdrom,readonly=on \
 -vga none -device VGA,xres=$X,yres=$Y,vgamem_mb=64,edid=on -device qemu-xhci -device usb-tablet -device usb-kbd \
 -netdev user,id=n0 -device virtio-net-pci,netdev=n0 \
 -virtfs local,path=/var/tmp/paneless-iefonts/share,mount_tag=s,security_model=none,id=s \
 -audiodev none,id=a0 -device ich9-intel-hda -device hda-output,audiodev=a0 \
 -vnc 127.0.0.1:18 -qmp unix:/var/tmp/paneless-iefonts/qmp.sock,server,nowait -display none ${EXTRA:-}
