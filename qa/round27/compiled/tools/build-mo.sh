#!/bin/bash
# mo.sh OUT : the .mo files from their .po, with the image's msgfmt (run in animations/tools/broot)
set -e; o=/w/$1; mkdir -p $o; cd /p
for p in branding/l10n/*.po; do msgfmt -o $o/$(basename ${p%.po}).mo $p; done
msgfmt -o $o/marco-win2k.mo $(ls theme-fixes/rootfs/usr/local/lib/*/theme-fixes/marco-win2k.po)
