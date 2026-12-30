#!/bin/sh
# rebuild the keys/ binaries (same flags as INTEGRATION.md gives for chroot-setup.sh)
cd "$(dirname "$0")/../rootfs/usr/local/lib/paneless/keys" || exit 1
gcc -shared -fPIC -O2 -Wall $(pkg-config --cflags gtk+-3.0) -o libpaneless-keys.so paneless-keys-module.c $(pkg-config --libs gtk+-3.0) &&
gcc -O2 -Wall -o ../../../bin/paneless-winkey paneless-winkey.c -lX11 && echo built
