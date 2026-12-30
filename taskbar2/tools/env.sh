# the session's GTK modules (X session files 62-67), for programs started into the running harness
L=/usr/local/lib/paneless; M=$L/branding/libpaneless-about.so:$L/theme-fixes/libpaneless-msgbox.so:$L/filedlg/libpaneless-filedlg.so:$L/combos/libpaneless-combos.so:$L/deskmenu/libpaneless-deskmenu.so:$L/keys/libpaneless-keys.so
export TENV="--setenv GTK3_MODULES $M"
