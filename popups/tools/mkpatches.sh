#!/bin/bash
# patches/*.patch = work/patched against the current tree, plus the build step; then a dry run of each alone and of all in sequence
FD="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; P="$(dirname "$FD")"; A=$(mktemp -d); W=$FD/work/patched; mkdir -p $A/a $A/b $FD/patches; rm -f $FD/patches/*.patch
one() { # NAME TREEPATH NEWFILE
  mkdir -p "$A/a/$(dirname "$2")" "$A/b/$(dirname "$2")"; cp "$P/$2" "$A/a/$2"; cp "$3" "$A/b/$2"
  (cd $A && diff -u "a/$2" "b/$2" | sed -E '1,2s/\t.*//' >> "$FD/patches/$1.patch"); }
one 01-balloon-rules filedlg/rootfs/usr/local/lib/paneless/filedlg/paneless-balloon $W/usr/local/lib/paneless/filedlg/paneless-balloon
one 02-msgbox-module theme-fixes/rootfs/usr/local/lib/paneless/theme-fixes/paneless-msgbox-module.c $W/usr/local/lib/paneless/theme-fixes/paneless-msgbox-module.c
one 03-plymouth-messages plymouth/paneless.script $W/plymouth/paneless.script
one 04-tablet-keyboard pixelbook/rootfs/usr/local/bin/pixelbook-tablet $W/usr/local/bin/pixelbook-tablet
python3 - "$P" "$A" <<'PY'
import sys
P, A = sys.argv[1:]
s = open(P + '/build.sh').read(); k = 'mkdir -p "$STAGE/pkginstall" && cp -a "$HERE/pkginstall/rootfs" "$STAGE/pkginstall/"\n'
assert s.count(k) == 1; open(A + '/build.sh', 'w').write(s.replace(k, k + 'mkdir -p "$STAGE/popups" && cp -a "$HERE/popups/rootfs" "$STAGE/popups/"\n'))
s = open(P + '/chroot-setup.sh').read(); k = 'log "Windows programs (wine/)'
assert s.count(k) == 1
open(A + '/chroot-setup.sh', 'w').write(s.replace(k, '''log "popups: windows and notices that open by themselves (low battery, unplugged drives, End Program, passwords, keyboard)"
cp -a "$S/popups/rootfs/." /             # after branding/ (two of its catalogs are extended), everyday/ and filedlg/
chmod 755 /usr/local/bin/zenity /usr/local/lib/paneless/popups/zenity-w2k /usr/local/lib/paneless/popups/gcr-prompter
if command -v gcc >/dev/null; then
  gcc -shared -fPIC -O2 -Wall -o /usr/local/lib/paneless/popups/libpaneless-prompt.so \\
      /usr/local/lib/paneless/popups/paneless-prompt-module.c || true   # a prebuilt .so is shipped anyway
fi
glib-compile-schemas /usr/share/glib-2.0/schemas   # On-Screen Keyboard defaults

''' + k))
PY
one 05-build build.sh $A/build.sh; one 05-build chroot-setup.sh $A/chroot-setup.sh
cd "$P"; r=0; for f in "$FD"/patches/*.patch; do patch -p1 --dry-run -s < "$f" >/dev/null && echo "alone ok   $(basename $f)" || { echo "FAILS      $f"; r=1; }; done
mkdir $A/s; for f in $(grep -h '^+++ b/' "$FD"/patches/*.patch | cut -c7-); do mkdir -p "$A/s/$(dirname $f)"; cp "$P/$f" "$A/s/$f"; done
cd $A/s; for f in "$FD"/patches/*.patch; do patch -p1 -s < "$f" && echo "in turn ok $(basename $f)" || r=1; done
bash -n $A/s/build.sh && bash -n $A/s/chroot-setup.sh && echo "scripts parse"
# with tray/'s patches first, if they are not merged yet
if [ -d "$P/tray/patches" ] && [ -z "$NOTRAY" ]; then rm -rf $A/t; mkdir $A/t; cd $A/t; for f in $(grep -h '^+++ b/' "$P"/tray/patches/*.patch "$FD"/patches/*.patch | cut -c7- | sort -u); do mkdir -p "$(dirname $f)"; cp "$P/$f" "$f" 2>/dev/null; done
  for f in "$P"/tray/patches/*.patch "$FD"/patches/*.patch; do patch -p1 -s -N < "$f" >/dev/null 2>&1 && echo "after tray/: ok $(basename $f)" || echo "after tray/: NOT clean $(basename $f)"; done; fi
rm -rf $A; exit $r
