#!/bin/bash
# build.sh: libment2k-lockcover.so beside its source
cd "$(dirname "$0")/../rootfs/security/rootfs/usr/local/lib/ment2k/security" || exit 1
gcc -shared -fPIC -O2 -s -Wall -Wextra -Wno-unused-parameter -fvisibility=hidden -Wl,-z,relro,-z,now -o libment2k-lockcover.so ment2k-lockcover-module.c \
  $(pkg-config --cflags gtk+-3.0) -lgtk-3 -lgdk-3 -lcairo -lgobject-2.0 -lglib-2.0 &&
objdump -T libment2k-lockcover.so | grep -o 'GLIBC_[0-9.]*' | sort -uV | tail -n 1
