#!/bin/bash
# mkpatches.sh: patches/NAME.patch for every file that exists in the tree already (new files are taken as they are), checked with --dry-run
Q=$(cd "$(dirname "$0")/.." && pwd); P=$(cd "$Q/../../.." && pwd); cd "$P" || exit 1; mkdir -p "$Q/patches"; rm -f "$Q"/patches/*.patch; n=0
one() { # tree file, my file
  [ -f "$1" ] || { echo "new: $1"; return; }
  cmp -s "$1" "$2" && { echo "SAME: $1"; return; }
  n=$((n+1)); o="$Q/patches/$(printf %02d $n)-$(basename "$1").patch"
  diff -u --label "a/$1" --label "b/$1" "$1" "$2" > "$o"
  patch -p1 --dry-run -s < "$o" >/dev/null || echo "DOES NOT APPLY: $o"
}
for d in "$Q"/rootfs/*/; do part=$(basename "$d")
  if [ "$part" = rootfs ]; then while IFS= read -r f; do one "rootfs/$f" "$Q/rootfs/rootfs/$f"; done < <(cd "$d" && find . -type f -printf '%P\n' | sort)
  else while IFS= read -r f; do one "$part/$f" "$Q/rootfs/$part/$f"; done < <(cd "$d" && find . -type f -printf '%P\n' | sort); fi
done
one plymouth/paneless.script "$Q/plymouth/paneless.script"
[ -f "$Q/HARDWARE.md" ] && one pixelbook/HARDWARE.md "$Q/HARDWARE.md"
echo "$n patches"
