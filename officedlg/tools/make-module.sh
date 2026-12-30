#!/bin/sh
# build libpaneless-officedlg.so (host with the GTK 3 headers)
D=$(dirname "$0")/../rootfs/usr/local/lib/paneless/officedlg
gcc -shared -fPIC -O2 -Wall $(pkg-config --cflags gtk+-3.0 gmodule-2.0) -Wl,--as-needed -o "$D/libpaneless-officedlg.so" "$D/paneless-officedlg.c" $(pkg-config --libs gtk+-3.0 gmodule-2.0 x11)
