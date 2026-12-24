#!/bin/bash
# merged /usr/local for the harness: MENT2K tools from the build tree + this module
S=/tmp/ment2k-scratch; L=$S/dm-local
P="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
rm -rf $L; mkdir -p $L/bin $L/lib/ment2k
for d in explorer shell2 apps cpl2 network admintools; do cp -a $P/$d/rootfs/usr/local/bin/. $L/bin/ 2>/dev/null; done
cp -a $P/admintools/rootfs/usr/local/lib/ment2k/admintools $L/lib/ment2k/ 2>/dev/null
cp -a $P/deskmenu/rootfs/usr/local/lib/ment2k/deskmenu $L/lib/ment2k/
# merged /usr/share/ment2k (Control Panel applets from apps/ + cpl2/, desktop launchers, theme-fixes art)
SH=$S/dm-share; rm -rf $SH; mkdir -p $SH
for d in rootfs theme-fixes apps cpl2 explorer shell2 branding; do [ -d $P/$d/rootfs/usr/share/ment2k ] && cp -a $P/$d/rootfs/usr/share/ment2k/. $SH/; done
[ -d $P/rootfs/usr/share/ment2k ] && cp -a $P/rootfs/usr/share/ment2k/. $SH/
# network tools code (ment2k-ncpa looks next to the script: ../../lib/ment2k/network)
cp -a $P/network/rootfs/usr/lib/ment2k/network $L/lib/ment2k/ 2>/dev/null
# harness-only stubs: log browser/mail launches (the rootfs firefox is a snap stub that cannot run here)
for b in exo-open xdg-email; do printf '#!/bin/sh\necho "%s $*" >> /tmp/t/launch.log\n[ -x /usr/bin/%s ] && exec /usr/bin/%s "$@"\n' $b $b $b > $L/bin/$b; chmod +x $L/bin/$b; done
# the other session GTK3 modules, in Xsession.d order (62 about, 63 msgbox, 64 filedlg, 65 combos), so the
# harness xfdesktop runs with the same module stack as the image
for d in branding/branding theme-fixes/theme-fixes filedlg/filedlg combos/combos; do
  mkdir -p $L/lib/ment2k/${d#*/}; cp -a $P/${d%/*}/rootfs/usr/local/lib/ment2k/${d#*/}/. $L/lib/ment2k/${d#*/}/; done
[ -f $L/lib/ment2k/theme-fixes/libment2k-msgbox.so ] || gcc -shared -fPIC -O2 -o $L/lib/ment2k/theme-fixes/libment2k-msgbox.so $L/lib/ment2k/theme-fixes/ment2k-msgbox-module.c
