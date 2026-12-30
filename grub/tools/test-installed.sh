#!/usr/bin/env bash
# Build a grub.cfg the way grub-mkconfig would on the installed system (our
# /etc/grub.d scripts + Ubuntu's real grub-mkconfig_lib, stubbed device probing,
# placeholder stock entries), then boot it in QEMU with the ISO's grubx64.efi.
#   tools/test-installed.sh ISO OUTDIR [extra qemu-test.py args]
set -euo pipefail
G="$(cd "$(dirname "$0")/.." && pwd)"
ISO="$1"; OUT="$2"; shift 2
W="$(mktemp -d "${TMPDIR:-/tmp}/ntldr-inst-XXXX")"
trap 'rm -rf "$W"' EXIT
R="$W/root"; E="$W/esp"
mkdir -p "$R/etc/grub.d" "$R/etc/default/grub.d" "$R/usr/share/paneless/grub/themes" "$R/boot" "$E/boot" "$W/lib"

# Ubuntu's real grub-mkconfig_lib + 00_header from the ISO's minimal layer
xorriso -osirrox on -indev "$ISO" -extract /casper/minimal.squashfs "$W/minimal.squashfs" >/dev/null 2>&1
unsquashfs -no-xattrs -q -d "$W/sq" "$W/minimal.squashfs" usr/share/grub/grub-mkconfig_lib etc/grub.d/00_header >/dev/null
cp "$W/sq/usr/share/grub/grub-mkconfig_lib" "$W/lib/"
cp "$W/sq/etc/grub.d/00_header" "$R/etc/grub.d/"
cp "$G"/rootfs/etc/grub.d/* "$R/etc/grub.d/"
cp "$G/rootfs/etc/default/grub.d/90-paneless.cfg" "$R/etc/default/grub.d/"
cp -a "$G/theme/ntldr" "$R/usr/share/paneless/grub/themes/"
# two kernels -> newest boots normally, older one is "Last Known Good"
xorriso -osirrox on -indev "$ISO" -extract /casper/vmlinuz "$R/boot/vmlinuz-7.0.0-15-generic" >/dev/null 2>&1
chmod u+w "$R/boot/vmlinuz-7.0.0-15-generic"
cp "$R/boot/vmlinuz-7.0.0-15-generic" "$R/boot/vmlinuz-7.0.0-14-generic"
for v in 7.0.0-15-generic 7.0.0-14-generic; do
  printf '070701%096d0000000B%08dTRAILER!!!\0\0\0\0' 0 0 > "$R/boot/initrd.img-$v"
done
cat > "$R/test-hook.sh" <<'HOOK'
prepare_grub_to_access_device () { echo "search --no-floppy --file --set=root /.disk/info"; }
make_system_path_relative_to_its_root () { echo "${1#$PANELESS_TEST_ROOT}"; }
version_sort () { LC_ALL=C sort -V "$@"; }   # host lacks /usr/lib/grub/grub-sort-version
HOOK

export PANELESS_TEST_ROOT="$R" pkgdatadir="$W/lib" GRUB_DEVICE=/dev/sda2 GRUB_DEVICE_BOOT=/dev/sda2 \
       GRUB_DEVICE_UUID= GRUB_FS=ext4 GRUB_CMDLINE_LINUX="console=ttyS0 ignore_loglevel" GRUB_CMDLINE_LINUX_DEFAULT="quiet splash"
CFG="$W/grub.cfg"
{
  echo "### fake 00_header (subset, what Ubuntu emits with 90-paneless.cfg) ###"
  echo 'function recordfail { set recordfail=1; }'
  echo 'function load_video { insmod all_video; }'
  echo 'loadfont unicode; insmod gfxterm; set gfxmode=640x480; terminal_output gfxterm'
  echo 'set timeout_style=hidden'; echo 'set timeout=0'
  sh "$R/etc/grub.d/09_paneless"
  echo "### placeholder 10_linux ###"
  echo "menuentry 'Ubuntu' { echo stock; }"
  echo "submenu 'Advanced options for Ubuntu' { menuentry 'Ubuntu, with Linux 7.0.0-15-generic' { echo stock; } }"
  echo "menuentry 'Memory test (memtest86+x64.efi)' { echo stock; }"
  sh "$R/etc/grub.d/25_paneless_end"
  echo "### simulated 30_os-prober (dual boot) ###"
  echo 'set timeout_style=menu'; echo 'if [ "${timeout}" = 0 ]; then set timeout=10; fi'
  echo "menuentry 'Windows Boot Manager (on /dev/nvme0n1p1)' --class windows { echo chain; }"
  echo "### 30_uefi-firmware ###"
  echo "menuentry 'UEFI Firmware Settings' { fwsetup }"
  sh "$R/etc/grub.d/42_paneless_f8"
} > "$CFG"
mkdir -p "$OUT"; cp "$CFG" "$OUT/installed-grub.cfg"
cp -a "$R/boot/." "$E/boot/"
rm -rf "$E/boot/grub"   # theme is copied by qemu-test.py
python3 -I "$G/tools/qemu-test.py" --iso "$ISO" --out "$OUT" --cfg "$CFG" --extra "$E" "$@"
