#!/bin/bash
# patches/NN-name.patch from private copies of the current tree (never edits the tree). WORK = scratch folder.
set -e
cd "$(dirname "$0")/.."; P=$PWD; W=${WORK:?}; rm -rf "$W/a" "$W/b" "$W/seq"; mkdir -p "$W/a" patches
F=(startmenu/rootfs/usr/local/bin/paneless-startmenu fonts/rootfs/usr/local/bin/paneless-hidpi
   filedlg/rootfs/usr/local/lib/paneless/filedlg/paneless-filedlg gtk4/theme/gtk-4.0/gtk-paneless.css chroot-setup.sh build.sh)
N=(01-startmenu-added-programs 02-qt6-font-smoothing 03-filedlg-stock-labels 04-gtk4-caption-text 05-chroot-setup 06-build)
(cd .. && cp -a --parents "${F[@]}" "$W/a/"); cp -a "$W/a" "$W/b"; cp -a "$W/a" "$W/seq"
python3 "$P/tools/edits.py" "$W/b"
rm -f patches/*.patch
for i in "${!F[@]}"; do (cd "$W" && diff -u --label "a/${F[i]}" --label "b/${F[i]}" "a/${F[i]}" "b/${F[i]}") > "patches/${N[i]}.patch" || true
  [ -s "patches/${N[i]}.patch" ] || { echo "empty: ${N[i]}"; exit 1; }
  (cd .. && patch -p1 --dry-run -s < "$P/patches/${N[i]}.patch") && echo "alone ok: ${N[i]}"
  (cd "$W/seq" && patch -p1 -s --no-backup-if-mismatch < "$P/patches/${N[i]}.patch") && echo "in sequence ok: ${N[i]}"; done
diff -r "$W/seq" "$W/b" && echo "sequence result = edited copy"
bash -n "$W/b/chroot-setup.sh" && bash -n "$W/b/build.sh" && python3 -m py_compile "$W/b/${F[0]}" "$W/b/${F[2]}" && echo syntax ok
