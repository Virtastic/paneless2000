#!/bin/bash
# private copies for shellfolders/: base = current tree + QA round 4 patches; work = base + our change.
# usage: rebase.sh        make a fresh base from the tree and re-apply our diff (old base -> work) on it
#        rebase.sh diff   write patches/*.patch (one per top-level folder) from base -> work
S=/tmp/paneless-scratch/sf; P="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"; FD=$P/shellfolders
LIST="explorer/rootfs/usr/lib/paneless-explorer explorer/rootfs/usr/local/bin startmenu/rootfs/usr/local/bin network/rootfs/usr/lib/paneless/network network/rootfs/usr/local/bin apps/rootfs/usr/local/bin apps/rootfs/usr/share/paneless cpl2/rootfs/usr/lib/paneless/cpl2 cpl2/rootfs/usr/local/bin cpl2/rootfs/usr/share/paneless/Control#Panel everyday/rootfs/usr/local/bin theme-fixes/rootfs/usr/share/themes/PANELESS/gtk-3.0/paneless-fixes.css rootfs/usr/local/bin rootfs/usr/share/paneless/desktop chroot-setup.sh"
mkbase() { local B=$1; rm -rf "$B"; mkdir -p "$B"; local f n
  for f in $LIST; do f=${f/\#/ }; [ -e "$P/$f" ] || { echo "no $f"; continue; }; mkdir -p "$B/$(dirname "$f")"; cp -a "$P/$f" "$B/$f"; done
  find "$B" -name __pycache__ -prune -exec rm -rf {} +
  for n in 00 01 02 04 06; do for f in "$P"/qa/round4/patches/$n-*.diff; do [ -f "$f" ] || continue
    if patch -p1 -s -f --dry-run -d "$B" < "$f" >/dev/null 2>&1; then patch -p1 -s -d "$B" < "$f"; echo "qa $n applied"
    elif patch -p1 -s -f -R --dry-run -d "$B" < "$f" >/dev/null 2>&1; then echo "qa $n already in the tree"; else echo "qa $n FAILED"; fi; done; done; }
case "$1" in
diff) mkdir -p "$FD/patches"; cd "$S" || exit 1; i=0
  for d in explorer cpl2 network apps startmenu everyday rootfs theme-fixes; do i=$((i+1)); o=$FD/patches/0$i-shellfolders-$d.patch; rm -f "$o"
    diff -ruN -x __pycache__ -x "*.orig" -x "*.rej" base/$d work/$d | sed -E 's#^(---) ("?)base/#\1 \2a/#; s#^(\+\+\+) ("?)work/#\1 \2b/#; /^diff -ruN/d' > "$o"; [ -s "$o" ] || rm -f "$o"; done; ls -l "$FD/patches";;
*) mkbase "$S/base.new"; cd "$S" || exit 1
  if [ -d work ]; then diff -ruN -x __pycache__ -x "*.orig" -x "*.rej" base work > ours.diff; cp -a base.new work.new; patch -p1 -s --no-backup-if-mismatch -d work.new < ours.diff && echo "our change re-applied" || { echo "REBASE CONFLICT, see work.new"; exit 1; }
    rm -rf work.old base.old; mv work work.old; mv base base.old; mv work.new work; else cp -a base.new work; fi; mv base.new base;;
esac
