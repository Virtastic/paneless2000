#!/bin/bash
# mods.sh NAME OUT : all modules of the tree at /p, with the image's compiler (flags of chroot-setup.sh and each part's INTEGRATION.md)
set -e; n=$1; O=/w/$2; mkdir -p $O; cd /tmp
F="-shared -fPIC -O2 -Wall -Wno-unused-parameter"; G="$(pkg-config --cflags gtk+-3.0)"; GL="$(pkg-config --libs gtk+-3.0)"
m() { local d=$1 s=$2 o=$3; shift 3; ( cd /p/$d; mkdir -p $O/$d; gcc $F $G -o $O/$d/$o $s "$@" ); echo $o; }
L=usr/local/lib/$n
m animations/rootfs/$L/effects $n-effects-module.c lib$n-effects.so $GL -lX11 -lXext -lXrender -lpthread
(cd /p/branding/rootfs/$L/branding; mkdir -p $O/branding/rootfs/$L/branding; gcc -shared -fPIC -O2 -fno-stack-protector -o $O/branding/rootfs/$L/branding/lib$n-about.so $n-about-module.c)
m combos/rootfs/$L/combos $n-combos-module.c lib$n-combos.so $GL
m deskmenu/rootfs/$L/deskmenu $n-deskmenu-module.c lib$n-deskmenu.so $GL -ldl
(G="$(pkg-config --cflags gtk+-3.0 x11 xdamage)"; m dragicons/rootfs/$L/dragicons $n-drag-module.c lib$n-drag.so $(pkg-config --libs gtk+-3.0 x11 xdamage))
G= m filedlg/rootfs/$L/filedlg $n-filedlg-module.c lib$n-filedlg.so
G= m futureapps/rootfs/$L/futureapps $n-apps3.c lib$n-apps3.so -ldl
mkdir -p $O/futureapps/rootfs/$L/futureapps/gio
G= m futureapps/rootfs/$L/futureapps $n-apps4.c gio/lib${n}apps4.so -ldl
m keys/rootfs/$L/a11y $n-a11y-module.c lib$n-a11y.so $GL
m keys/rootfs/$L/cues $n-cues-module.c lib$n-cues.so $GL
m keys/rootfs/$L/keys $n-keys-module.c lib$n-keys.so $GL
mkdir -p $O/keys/rootfs/usr/local/bin; gcc -O2 -Wall -o $O/keys/rootfs/usr/local/bin/$n-winkey /p/keys/rootfs/$L/keys/$n-winkey.c -lX11
G= m linuxapps/rootfs/$L/linuxapps $n-gtk3app.c lib$n-gtk3app.so -ldl
G= m linuxapps/rootfs/$L/linuxapps $n-gtk4app.c lib$n-gtk4app.so -ldl
(G="$(pkg-config --cflags gtk+-3.0 gmodule-2.0) -Wl,--as-needed"; m officedlg/rootfs/$L/officedlg $n-officedlg.c lib$n-officedlg.so $(pkg-config --libs gtk+-3.0 gmodule-2.0 x11))
(G="$(pkg-config --cflags gtk+-3.0 gio-unix-2.0)"; m panelmenus/rootfs/$L/panelmenus $n-panelmenus-module.c lib$n-panelmenus.so $GL -ldl)
G= m popups/rootfs/$L/popups $n-prompt-module.c lib$n-prompt.so
m security/rootfs/$L/security $n-lockcover-module.c lib$n-lockcover.so $GL
P=taskbar3/rootfs/usr/lib/x86_64-linux-gnu/xfce4/panel/plugins; mkdir -p $O/$P
gcc $F $(pkg-config --cflags gtk+-3.0 gio-unix-2.0) -o $O/$P/lib$n-toolbar.so /p/taskbar3/rootfs/$L/taskbar/$n-toolbar.c $GL -lX11
gcc $F $(pkg-config --cflags gtk+-3.0 gio-unix-2.0) -o $O/$P/../t.so /p/taskbar3/rootfs/$L/taskbar/$n-taskbar-module.c $GL -lX11; mkdir -p $O/taskbar3/rootfs/$L/taskbar; mv $O/$P/../t.so $O/taskbar3/rootfs/$L/taskbar/lib$n-taskbar.so
G= m theme-fixes/rootfs/$L/theme-fixes $n-msgbox-module.c lib$n-msgbox.so
echo all
