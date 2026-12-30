#!/bin/bash
# QA round 4 VM on the TRIAL ISO (read-only cdrom), 3 GB per coordinator, VNC :20, QMP + 9p under /var/tmp/paneless-qa4
exec qemu-system-x86_64 -name paneless-qa4-trial -machine q35,accel=kvm -cpu host -smp 4 -m 3072 \
 -drive if=pflash,format=raw,readonly=on,file=/usr/share/edk2/x64/OVMF_CODE.4m.fd \
 -drive if=pflash,format=raw,file=/var/tmp/paneless-qa4/OVMF_VARS-trial.fd \
 -drive file=/var/tmp/paneless-build/vm/trial.iso,media=cdrom,readonly=on \
 -vga none -device VGA,xres=1024,yres=768,vgamem_mb=32,edid=on -device qemu-xhci -device usb-tablet -device usb-kbd \
 -netdev user,id=n0 -device virtio-net-pci,netdev=n0 \
 -virtfs local,path=/var/tmp/paneless-qa4/share,mount_tag=s,security_model=none,id=s \
 -audiodev none,id=a0 -device ich9-intel-hda -device hda-output,audiodev=a0 \
 -vnc 127.0.0.1:20 -qmp unix:/var/tmp/paneless-qa4/qmp.sock,server,nowait -display none ${EXTRA:-}
