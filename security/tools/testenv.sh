#!/bin/bash
# Test environment for the MENT2K security UI on a host (Xvfb, no sudo).
# Usage: source tools/testenv.sh   then   start_x  ;  shot name.png ; stop_x
SP=/tmp/ment2k-scratch
SEC="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PROJ="$(dirname "$SEC")"
U=/var/tmp/ment2k-build/upper
E=$SP/env
mkdir -p $E/share/themes $E/share/icons $E/config/gtk-3.0 $E/fontconfig $E/home
ln -sfn "$U/usr/share/themes/MENT2K" $E/share/themes/MENT2K
ln -sfn "$U/usr/share/themes/Redmond97 Millennium" "$E/share/themes/Redmond97 Millennium"
ln -sfn "$PROJ/icons/theme/Win2K" $E/share/icons/Win2K
ln -sfn "$U/usr/share/icons/Idk2k" $E/share/icons/Idk2k 2>/dev/null
cat > $E/fontconfig/fonts.conf <<FC
<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd">
<fontconfig><include ignore_missing="yes">/etc/fonts/fonts.conf</include>
<dir>$U/usr/share/fonts/truetype/wine</dir><cachedir>$E/fontconfig/cache</cachedir></fontconfig>
FC
cat > $E/config/gtk-3.0/settings.ini <<GS
[Settings]
gtk-theme-name=MENT2K
gtk-icon-theme-name=Win2K
gtk-font-name=Tahoma 8
gtk-xft-antialias=0
gtk-xft-hinting=1
gtk-xft-hintstyle=hintfull
gtk-xft-dpi=98304
gtk-enable-animations=0
GS
export FONTCONFIG_FILE=$E/fontconfig/fonts.conf
export XDG_DATA_DIRS=$E/share:/usr/share
export XDG_CONFIG_HOME=$E/config
export GSETTINGS_SCHEMA_DIR=$E/schemas
export GSETTINGS_BACKEND=memory
export LD_LIBRARY_PATH=$SP/sysroot/usr/lib/x86_64-linux-gnu
export GI_TYPELIB_PATH=$SP/sysroot/usr/lib/x86_64-linux-gnu/girepository-1.0
export NO_AT_BRIDGE=1 GDK_BACKEND=x11
export SEC PROJ E U SP
export MENT2K_SEC_ROOT="$SEC/rootfs" MENT2K_SECURITY_DATA="$SEC/rootfs/usr/share/ment2k/security" MENT2K_SECURITY_LIB="$SEC/rootfs/usr/local/lib/ment2k/security" PATH="$SEC/rootfs/usr/local/bin:$PROJ/sounds/rootfs/usr/local/bin:$PATH" MENT2K_SHUTDOWN_DIALOG="$PROJ/sounds/rootfs/usr/local/lib/ment2k/shutdown-dialog.py"
export DISPLAY=:94
start_x() {
  Xvfb :94 -screen 0 ${1:-800x600x24} -nolisten tcp >/dev/null 2>&1 & echo $! > $E/xvfb.pid; sleep 1
  xsetroot -solid '#3a6ea5' 2>/dev/null
  marco --no-composite --replace >/dev/null 2>&1 & echo $! > $E/marco.pid; sleep 1
}
stop_x() { kill $(cat $E/marco.pid) $(cat $E/xvfb.pid) 2>/dev/null; }
shot() { import -window root "$SEC/screenshots/$1"; }
