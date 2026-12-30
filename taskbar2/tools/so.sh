#!/bin/bash
# so.sh: build libpaneless-msgbox.so from taskbar2/work/b in the Ubuntu 26.04 build root; put the work copies into the test root
P="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"; L=usr/local/lib/paneless/theme-fixes; R=/var/tmp/paneless-tray/root
$P/tray/tools/broot gcc -shared -fPIC -O2 -Wall -o /w/libpaneless-msgbox.so /p/taskbar2/work/b/theme-fixes/rootfs/$L/paneless-msgbox-module.c || exit 1
mv /var/tmp/paneless-tray/libpaneless-msgbox.so $P/taskbar2/work/b/theme-fixes/rootfs/$L/libpaneless-msgbox.so
DL=usr/local/lib/paneless/deskmenu
$P/tray/tools/broot sh -c "gcc -shared -fPIC -O2 -Wall \$(pkg-config --cflags gtk+-3.0) -o /w/libpaneless-deskmenu.so /p/taskbar2/work/b/deskmenu/rootfs/$DL/paneless-deskmenu-module.c \$(pkg-config --libs gtk+-3.0) -ldl" || exit 1
mv /var/tmp/paneless-tray/libpaneless-deskmenu.so $P/taskbar2/work/b/deskmenu/rootfs/$DL/
KL=usr/local/lib/paneless/keys
$P/tray/tools/broot sh -c "gcc -shared -fPIC -O2 -Wall \$(pkg-config --cflags gtk+-3.0) -o /w/libpaneless-keys.so /p/taskbar2/work/b/keys/rootfs/$KL/paneless-keys-module.c \$(pkg-config --libs gtk+-3.0)" || exit 1
mv /var/tmp/paneless-tray/libpaneless-keys.so $P/taskbar2/work/b/keys/rootfs/$KL/
rm -f $R/$KL/libpaneless-keys.so $R/$L/libpaneless-msgbox.so $R/$DL/libpaneless-deskmenu.so
for d in $P/taskbar2/work/b/*/rootfs; do cp -a --no-preserve=ownership $d/. $R/; done
unshare -r chroot $R /usr/bin/python3 -B /usr/local/lib/paneless/perf/finalize.py --no-icons 2>&1 | tail -1
