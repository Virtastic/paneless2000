#!/bin/bash
# discordwin harness layers (from popups/tools/mklayer.sh): cur = what the build tree changed since the built image;
# new = discordwin/rootfs + paneless.cfg with our patch.   usage: tools/mklayer.sh [new]   ("new" = only the new layer)
S=/tmp/paneless-scratch; K=$S/dcw
NEW=${NEW:-$K/new}
FD="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; P="$(dirname "$FD")"
if [ "$1" != new ]; then
  rm -rf "$K/cur"; mkdir -p "$K/cur"
  for d in rootfs network/rootfs everyday/rootfs startmenu/rootfs security/rootfs theme-fixes/rootfs helpbtn/rootfs sounds/rootfs \
           pixelbook/rootfs apps/rootfs cpl2/rootfs explorer/rootfs shell2/rootfs combos/rootfs deskmenu/rootfs filedlg/rootfs \
           logon-browser/firefox/rootfs iefonts/rootfs pkginstall/rootfs tray/rootfs keys/rootfs; do
    [ -d "$P/$d" ] && cp -a --reflink=auto "$P/$d/." "$K/cur/"
  done
  rm -rf "$K/cur/usr/share/themes" "$K/cur/usr/share/glib-2.0"
  (cd "$K/cur" && find . -name '*.so' | while read -r f; do [ -f "$S/popups/img/paneless/$f" ] && rm "$f"; done)
  mkdir -p "$K/cur/usr/lib/locale" && cp -a "$S/popups/loc/en_US.UTF-8" "$K/cur/usr/lib/locale/en_US.utf8"
fi
rm -rf "$NEW"; mkdir -p "$NEW/usr/lib/firefox"; cp -a "$FD/rootfs/." "$NEW/"
cp "$P/logon-browser/firefox/rootfs/usr/lib/firefox/paneless.cfg" "$NEW/usr/lib/firefox/"
(cd "$NEW/usr/lib/firefox" && patch -s paneless.cfg < "$FD/patches/01-paneless-cfg-discord-branch.patch")
# test only: errors of the window script go to a file too
sed -i 's#catch (e) { Services.console.logStringMessage("discord-window.js#catch (e) { const F = Components.classes["@mozilla.org/file/local;1"].createInstance(Components.interfaces.nsIFile); F.initWithPath("/tmp/t/err.txt"); const O = Components.classes["@mozilla.org/network/file-output-stream;1"].createInstance(Components.interfaces.nsIFileOutputStream); O.init(F, 0x1A, 0o644, 0); const T = e + "\\n" + e.stack; O.write(T, T.length); O.close(); Services.console.logStringMessage("discord-window.js#' "$NEW/usr/lib/firefox/paneless.cfg"
echo "cur $(du -sh "$K/cur" | cut -f1)  new $(du -sh "$NEW" | cut -f1)"
