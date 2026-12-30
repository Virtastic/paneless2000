#!/usr/bin/env python3
"""Regenerates patches/*.patch against the current tree (the tree itself is never written)."""
import difflib, os
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.join(H, "../.."); O = os.path.join(H, "../patches")
def patch(name, f, edits):
    a = open(os.path.join(R, f)).read(); b = a
    for old, new in edits:
        assert b.count(old) == 1, (f, old, b.count(old)); b = b.replace(old, new)
    open(os.path.join(O, name), "w").writelines(difflib.unified_diff(a.splitlines(1), b.splitlines(1), "a/" + f, "b/" + f))
A = 'log "filedlg: Win2K common dialogs (module + portal), tooltips, balloons"\n'
patch("01-chroot-setup-linuxapps.patch", "chroot-setup.sh", [(A, r'''log "linuxapps: Atril, GIMP, HexChat, Rhythmbox, Transmission, simple-scan, Engrampa, Imaging as Win2K programs; file types"
cp -a "$S/linuxapps/rootfs/." /          # after branding/ (its simple-scan and Volume Control entries are replaced)
chmod 755 /usr/local/lib/paneless/linuxapps/launch
if command -v gcc >/dev/null; then
  for m in gtk3app gtk4app; do
    gcc -shared -fPIC -O2 -Wall -o /usr/local/lib/paneless/linuxapps/libpaneless-$m.so \
        /usr/local/lib/paneless/linuxapps/paneless-$m.c -ldl || true   # prebuilt .so shipped
  done
fi
glib-compile-schemas /usr/share/glib-2.0/schemas
update-desktop-database -q /usr/share/applications /usr/local/share/applications || true
gtk-update-icon-cache -f -t -q /usr/share/icons/Win2K || true

''' + A)])
B = '  gstreamer1.0-pipewire gstreamer1.0-libav abiword ristretto gtkterm >/dev/null'
patch("02-chroot-setup-wma-wmv.patch", "chroot-setup.sh", [(B, B.replace("gstreamer1.0-libav ", "gstreamer1.0-libav gstreamer1.0-plugins-ugly "))])
C = 'rsync -a --exclude screenshots --exclude tools --exclude refs --exclude patches "$HERE/deskmenu/" "$STAGE/deskmenu/"\n'
patch("03-build-stage-linuxapps.patch", "build.sh", [(C, C + C.replace("deskmenu", "linuxapps"))])
