#!/bin/bash
# start.sh [1|2]: tray/'s harness with the session's GTK modules and the resident Start menu; 1 = 800x600, 2 = 1600x1200 at 2x
T="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../tray/tools" && pwd)"; S=${1:-1}
L=/usr/local/lib/ment2k; M=$L/branding/libment2k-about.so:$L/theme-fixes/libment2k-msgbox.so:$L/filedlg/libment2k-filedlg.so:$L/combos/libment2k-combos.so:$L/deskmenu/libment2k-deskmenu.so:$L/keys/libment2k-keys.so
[ $S = 2 ] && R=1600x1200 || R=800x600
TENV="--setenv GTK3_MODULES $M --setenv MOCKNET 1 --setenv XCMD ${XCMD:-ment2k-startmenu}" "$T/h" start $R $S
