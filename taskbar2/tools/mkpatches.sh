#!/bin/bash
# mkpatches.sh: patches/NN-name.patch = current tree -> work/b, each with a dry run; binaries go to files/ (copied, not patched)
P="$(cd "$(dirname "$0")/../.." && pwd)"; cd $P; O=taskbar2/patches; rm -f $O/*.patch
mk() { local o=$O/$1.patch; shift; for f; do diff -u --label a/$f --label b/$f $f taskbar2/work/b/$f; done > $o; [ -s $o ] || { rm $o; return; }; patch -p1 --dry-run -s < $o && echo "ok $o"; }
SM=startmenu/rootfs/usr; TF=theme-fixes/rootfs/usr
# merged by the coordinator (patches/merged): mk 01-start-button $SM/share/paneless/startmenu/panel-start-button.css $SM/local/bin/paneless-startmenu $TF/local/lib/paneless/theme-fixes/paneless-msgbox-module.c
[ -x taskbar2/tools/mkmore.sh ] && . taskbar2/tools/mkmore.sh
so=$TF/local/lib/paneless/theme-fixes/libpaneless-msgbox.so; mkdir -p taskbar2/files/$(dirname $so); cp -p taskbar2/work/b/$so taskbar2/files/$so
