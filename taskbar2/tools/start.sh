#!/bin/bash
# start.sh [1|2]: tray/'s harness with the session's GTK modules and the resident Start menu; 1 = 800x600, 2 = 1600x1200 at 2x
T="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../tray/tools" && pwd)"; S=${1:-1}
L=/usr/local/lib/paneless; M=$L/branding/libpaneless-about.so:$L/theme-fixes/libpaneless-msgbox.so:$L/filedlg/libpaneless-filedlg.so:$L/combos/libpaneless-combos.so:$L/deskmenu/libpaneless-deskmenu.so:$L/keys/libpaneless-keys.so
[ $S = 2 ] && R=1600x1200 || R=800x600
TENV="--setenv GTK3_MODULES $M --setenv MOCKNET 1 --setenv XCMD ${XCMD:-paneless-startmenu}" "$T/h" start $R $S
