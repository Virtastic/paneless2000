#!/bin/bash
# the two modules, in the image's own build root (project read-only)
D=/p/qa/round26/policy/rootfs/deskmenu/rootfs/usr/local/lib/ment2k/deskmenu; T=/p/qa/round26/policy/rootfs/taskbar3/rootfs/usr/local/lib/ment2k/taskbar
mkdir -p /w/r26policy; cp /p/deskmenu/rootfs/usr/local/lib/ment2k/deskmenu/*.h /p/taskbar3/rootfs/usr/local/lib/ment2k/taskbar/*.h $D/* $T/* /w/r26policy/; cd /w/r26policy
gcc -shared -fPIC -O2 -Wall $(pkg-config --cflags gtk+-3.0 gio-unix-2.0) -o libment2k-deskmenu.so ment2k-deskmenu-module.c $(pkg-config --libs gtk+-3.0) -ldl &&
gcc -shared -fPIC -O2 -Wall -Wno-unused-parameter $(pkg-config --cflags gtk+-3.0 gio-unix-2.0) -o libment2k-taskbar.so ment2k-taskbar-module.c $(pkg-config --libs gtk+-3.0) -lX11 && ls -l *.so
