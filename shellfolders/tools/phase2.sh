#!/bin/bash
# second round (patches from 10 up). Private copies in a new directory each time; nothing is removed.
# usage: phase2.sh new          base + work from the current tree (path kept in $S/p2.path)
#        phase2.sh rebase       new base from the tree, our change re-applied on it
#        phase2.sh diff         write patches/1N-*.patch from base -> work
#        phase2.sh merged       full copy of the tree's rootfs folders + our change + our rootfs, for PATCHED= (prints the path)
S=/tmp/paneless-scratch/sf; P="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"; FD=$P/shellfolders
TOPS="explorer cpl2 network apps startmenu everyday filedlg"
new() { local d f; d=$(mktemp -d "$S/p2-XXXXXX"); mkdir "$d/base"; for f in $TOPS; do mkdir "$d/base/$f"; cp -a "$P/$f/rootfs" "$d/base/$f/"; done; cp -a "$d/base" "$d/work"; echo "$d"; }
X=(-x __pycache__ -x "*.orig" -x "*.rej")
case "$1" in
new) d=$(new); echo "$d" > "$S/p2.path"; echo "$d";;
rebase) o=$(cat "$S/p2.path"); d=$(new); (cd "$o" && diff -ruN "${X[@]}" base work) > "$d/ours.diff"
  if patch -p1 -s --no-backup-if-mismatch -d "$d/work" < "$d/ours.diff"; then echo "$d" > "$S/p2.path"; echo "re-applied: $d"; else echo "CONFLICT, see $d/work"; exit 1; fi;;
diff) d=$(cat "$S/p2.path"); cd "$d" || exit 1; i=9; for f in $TOPS; do i=$((i+1)); o=$FD/patches/$i-shellfolders-$f.patch
    t=$(diff -ruN "${X[@]}" base/$f work/$f | sed -E 's#^(---) ("?)base/#\1 \2a/#; s#^(\+\+\+) ("?)work/#\1 \2b/#; /^diff -ruN/d'); [ -n "$t" ] && printf '%s\n' "$t" > "$o" && wc -l "$o"; done;;
merged) d=$(cat "$S/p2.path"); m=$(mktemp -d "$S/m2-XXXXXX"); for f in $TOPS; do cp -a "$d/work/$f/rootfs/." "$m/"; done
  t=usr/share/themes/PANELESS/gtk-3.0; mkdir -p "$m/$t"; cp "$P/theme-fixes/rootfs/$t/paneless-fixes.css" "$m/$t/"
  mkdir -p "$m/$t/assets"; cp "$P/gtk4/theme/gtk-4.0/assets/notebook_top_checked@2.png" "$m/$t/assets/"      # the build makes this one
  for f in pkginstall tray shell3; do [ -d "$P/$f/rootfs" ] && cp -a "$P/$f/rootfs/." "$m/"; done; cp -a "$FD/rootfs/." "$m/"; echo "$m" > "$S/m2.path"; echo "$m";;
esac
