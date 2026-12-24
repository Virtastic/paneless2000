# the session's GTK modules (X session files 62-67), for programs started into the running harness
L=/usr/local/lib/ment2k; M=$L/branding/libment2k-about.so:$L/theme-fixes/libment2k-msgbox.so:$L/filedlg/libment2k-filedlg.so:$L/combos/libment2k-combos.so:$L/deskmenu/libment2k-deskmenu.so:$L/keys/libment2k-keys.so
export TENV="--setenv GTK3_MODULES $M"
