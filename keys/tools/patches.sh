#!/bin/bash
# write every patch in keys/patches from the working copies, each with its own dry run
cd "$(dirname "$0")/../.." && mkdir -p keys/patches; W=keys/tools/wc.sh; E=explorer/rootfs/usr/lib/paneless-explorer
$W diff 01-session-setup-keys.diff rootfs/usr/local/bin/paneless-session-setup everyday/rootfs/usr/local/bin/paneless-everyday-setup
$W diff 02-startmenu-stuck-button-utilman.diff startmenu/rootfs/usr/local/bin/paneless-startmenu
$W diff 03-explorer-keys-mouse-clipboard.diff $E/explorer.py $E/views.py $E/fileops.py
$W diff 04-desktop-icons-keys-rename.diff deskmenu/rootfs/usr/local/lib/paneless/deskmenu/paneless-deskmenu-module.c
$W diff 05-f1-help-in-dialogs.diff helpbtn/rootfs/usr/lib/python3/dist-packages/paneless_helpbtn.py
$W diff 06-pixelbook-keyd-chords.diff pixelbook/rootfs/usr/share/pixelbook-kit/paneless/keyd-eve.conf
$W diff 07-build-stage-and-chroot-setup.diff build.sh chroot-setup.sh
