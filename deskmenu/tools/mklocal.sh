#!/bin/bash
# merged /usr/local for the harness: PANELESS tools from the build tree + this module
S=/tmp/paneless-scratch; L=$S/dm-local
P="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
rm -rf $L; mkdir -p $L/bin $L/lib/paneless
for d in explorer shell2 apps cpl2 network admintools; do cp -a $P/$d/rootfs/usr/local/bin/. $L/bin/ 2>/dev/null; done
cp -a $P/admintools/rootfs/usr/local/lib/paneless/admintools $L/lib/paneless/ 2>/dev/null
cp -a $P/deskmenu/rootfs/usr/local/lib/paneless/deskmenu $L/lib/paneless/
# merged /usr/share/paneless (Control Panel applets from apps/ + cpl2/, desktop launchers, theme-fixes art)
SH=$S/dm-share; rm -rf $SH; mkdir -p $SH
for d in rootfs theme-fixes apps cpl2 explorer shell2 branding; do [ -d $P/$d/rootfs/usr/share/paneless ] && cp -a $P/$d/rootfs/usr/share/paneless/. $SH/; done
[ -d $P/rootfs/usr/share/paneless ] && cp -a $P/rootfs/usr/share/paneless/. $SH/
# network tools code (paneless-ncpa looks next to the script: ../../lib/paneless/network)
cp -a $P/network/rootfs/usr/lib/paneless/network $L/lib/paneless/ 2>/dev/null
# harness-only stubs: log browser/mail launches (the rootfs firefox is a snap stub that cannot run here)
for b in exo-open xdg-email; do printf '#!/bin/sh\necho "%s $*" >> /tmp/t/launch.log\n[ -x /usr/bin/%s ] && exec /usr/bin/%s "$@"\n' $b $b $b > $L/bin/$b; chmod +x $L/bin/$b; done
# the other session GTK3 modules, in Xsession.d order (62 about, 63 msgbox, 64 filedlg, 65 combos), so the
# harness xfdesktop runs with the same module stack as the image
for d in branding/branding theme-fixes/theme-fixes filedlg/filedlg combos/combos; do
  mkdir -p $L/lib/paneless/${d#*/}; cp -a $P/${d%/*}/rootfs/usr/local/lib/paneless/${d#*/}/. $L/lib/paneless/${d#*/}/; done
[ -f $L/lib/paneless/theme-fixes/libpaneless-msgbox.so ] || gcc -shared -fPIC -O2 -o $L/lib/paneless/theme-fixes/libpaneless-msgbox.so $L/lib/paneless/theme-fixes/paneless-msgbox-module.c
