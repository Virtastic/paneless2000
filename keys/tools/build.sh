#!/bin/sh
# rebuild the keys/ binaries (same flags as INTEGRATION.md gives for chroot-setup.sh)
cd "$(dirname "$0")/../rootfs/usr/local/lib/ment2k/keys" || exit 1
gcc -shared -fPIC -O2 -Wall $(pkg-config --cflags gtk+-3.0) -o libment2k-keys.so ment2k-keys-module.c $(pkg-config --libs gtk+-3.0) &&
gcc -O2 -Wall -o ../../../bin/ment2k-winkey ment2k-winkey.c -lX11 && echo built
