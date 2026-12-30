#!/bin/bash
# vm.sh NAME DISPLAY [qemu options]: start a test VM on disk $W/vm/NAME.raw. MODE=2x: 2400x1600 screen. CD=file.iso: start from it.
# Own files only: $W/vm. QMP $W/vm/NAME.qmp, root console on $W/vm/NAME.ser (after the test hook is in), USB stick with USB=file.
W=${W:-/var/tmp/paneless-update}; N=$1; D=$2; shift 2; V=$W/vm; C=/usr/share/edk2/x64
[ -e "$V/$N-vars.fd" ] || cp $C/OVMF_VARS.4m.fd "$V/$N-vars.fd"
R="xres=1280,yres=800"; [ "${MODE:-}" = 2x ] && R="xres=2400,yres=1600"
O=(); [ -n "${CD:-}" ] && O+=(-cdrom "$CD" -boot d)
[ -n "${USB:-}" ] && O+=(-drive "if=none,id=stick,format=raw,file=$USB" -device usb-storage,drive=stick,removable=on)
rm -f "$V/$N.qmp" "$V/$N.ser" "$V/$N.qmp.size"
exec qemu-system-x86_64 -name "w2k-upd-$N" -enable-kvm -machine q35 -cpu host -smp 4 -m "${MEM:-4096}" \
  -drive if=pflash,format=raw,readonly=on,file=$C/OVMF_CODE.4m.fd -drive if=pflash,format=raw,file="$V/$N-vars.fd" \
  -device ${HC:-qemu-xhci} -device usb-tablet \
  -drive file="$V/$N.raw",format=raw,if=virtio,cache=${CACHE:-writeback} "${O[@]}" -vga none -device VGA,vgamem_mb=64,$R,edid=on -display none \
  -vnc 127.0.0.1:$D -qmp unix:"$V/$N.qmp",server,nowait -serial unix:"$V/$N.ser",server,nowait \
  -device intel-hda -device hda-duplex -nic user,model=virtio-net-pci "$@" > "$V/$N.log" 2>&1
