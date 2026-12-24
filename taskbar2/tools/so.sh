#!/bin/bash
# so.sh: build libment2k-msgbox.so from taskbar2/work/b in the Ubuntu 26.04 build root; put the work copies into the test root
P="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"; L=usr/local/lib/ment2k/theme-fixes; R=/var/tmp/ment2k-tray/root
$P/tray/tools/broot gcc -shared -fPIC -O2 -Wall -o /w/libment2k-msgbox.so /p/taskbar2/work/b/theme-fixes/rootfs/$L/ment2k-msgbox-module.c || exit 1
mv /var/tmp/ment2k-tray/libment2k-msgbox.so $P/taskbar2/work/b/theme-fixes/rootfs/$L/libment2k-msgbox.so
DL=usr/local/lib/ment2k/deskmenu
$P/tray/tools/broot sh -c "gcc -shared -fPIC -O2 -Wall \$(pkg-config --cflags gtk+-3.0) -o /w/libment2k-deskmenu.so /p/taskbar2/work/b/deskmenu/rootfs/$DL/ment2k-deskmenu-module.c \$(pkg-config --libs gtk+-3.0) -ldl" || exit 1
mv /var/tmp/ment2k-tray/libment2k-deskmenu.so $P/taskbar2/work/b/deskmenu/rootfs/$DL/
KL=usr/local/lib/ment2k/keys
$P/tray/tools/broot sh -c "gcc -shared -fPIC -O2 -Wall \$(pkg-config --cflags gtk+-3.0) -o /w/libment2k-keys.so /p/taskbar2/work/b/keys/rootfs/$KL/ment2k-keys-module.c \$(pkg-config --libs gtk+-3.0)" || exit 1
mv /var/tmp/ment2k-tray/libment2k-keys.so $P/taskbar2/work/b/keys/rootfs/$KL/
rm -f $R/$KL/libment2k-keys.so $R/$L/libment2k-msgbox.so $R/$DL/libment2k-deskmenu.so
for d in $P/taskbar2/work/b/*/rootfs; do cp -a --no-preserve=ownership $d/. $R/; done
unshare -r chroot $R /usr/bin/python3 -B /usr/local/lib/ment2k/perf/finalize.py --no-icons 2>&1 | tail -1
