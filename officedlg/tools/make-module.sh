#!/bin/sh
# build libment2k-officedlg.so (host with the GTK 3 headers)
D=$(dirname "$0")/../rootfs/usr/local/lib/ment2k/officedlg
gcc -shared -fPIC -O2 -Wall $(pkg-config --cflags gtk+-3.0 gmodule-2.0) -Wl,--as-needed -o "$D/libment2k-officedlg.so" "$D/ment2k-officedlg.c" $(pkg-config --libs gtk+-3.0 gmodule-2.0 x11)
