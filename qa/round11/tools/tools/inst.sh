#!/bin/bash
# installed.sh AREA VNC [2x]: an INSTALLED test machine (final18 = release 6, own copy of the disk) for the scan; run it through vmslot.sh in the background.
# Files in /var/tmp/paneless-r11/AREA: disk.raw (made at the first start; base.raw stays untouched), qmp.sock (driver: /tmp/paneless-scratch/qmp.py, see its use in /tmp/paneless-scratch/fullinst12.sh, change the socket path in a copy of your own). The guest reaches the host at 10.0.2.2.
# The account and its password are the ones of $S/testpw's machine: the password is only for typing into the test machine, never write it down or show it in pictures.
D=/var/tmp/paneless-r11/$1; V=$2; mkdir -p "$D"
[ -n "$1" ] && [ -n "$2" ] || { echo "installed.sh AREA VNC [2x]"; exit 2; }
[ -e "$D/disk.raw" ] || { cp --reflink=always /var/tmp/paneless-r11/base.raw "$D/disk.raw"; cp /var/tmp/paneless-r11/base-vars.fd "$D/vars.fd"; chmod 644 "$D/disk.raw" "$D/vars.fd"; }
R=xres=1280,yres=800; [ "$3" = 2x ] && R=xres=2400,yres=1600
[ -e "$D/nv.img" ] || truncate -s 1G "$D/nv.img"
exec qemu-system-x86_64 -name "r11-$1" -enable-kvm -machine q35 -cpu host -smp 4 -m 4096 -drive if=pflash,format=raw,readonly=on,file=/usr/share/edk2/x64/OVMF_CODE.4m.fd \
 -drive if=pflash,format=raw,file="$D/vars.fd" -drive file="$D/disk.raw",format=raw,if=virtio -vga none -device VGA,vgamem_mb=64,$R,edid=on -display none -vnc 127.0.0.1:$V \
 -qmp unix:"$D/qmp.sock",server,nowait -device intel-hda -device hda-duplex -nic user,model=virtio-net-pci -device qemu-xhci -device usb-tablet -drive file="$D/nv.img",format=raw,if=none,id=nv0 -device nvme,id=nvtest,drive=nv0,serial=TESTDISK1
