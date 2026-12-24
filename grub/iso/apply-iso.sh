#!/usr/bin/env bash
# Turn build.sh's edited grub.cfg/loopback.cfg into the Windows 2000 NTLDR menu.
#   grub/iso/apply-iso.sh "$OUT"      (rewrites $OUT/grub.cfg and $OUT/loopback.cfg in place)
# Kernel command lines (incl. layerfs-path=) are copied verbatim by apply-iso.py.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
OUT="$1"
for kind in grub loopback; do
  f="$OUT/$kind.cfg"
  [ -f "$f" ] || continue
  python3 -I "$HERE/apply-iso.py" "$kind" "$f" "$f.ntldr"
  mv "$f.ntldr" "$f"
done
grep -q "Microsoft Windows 2000 Professional" "$OUT/grub.cfg" || { echo "apply-iso: grub.cfg rewrite failed"; exit 1; }
grep -q -- "--hotkey=f8" "$OUT/grub.cfg" || { echo "apply-iso: F8 menu missing"; exit 1; }
