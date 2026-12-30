#!/bin/bash
# build.sh: libpaneless-lockcover.so beside its source
cd "$(dirname "$0")/../rootfs/security/rootfs/usr/local/lib/paneless/security" || exit 1
gcc -shared -fPIC -O2 -s -Wall -Wextra -Wno-unused-parameter -fvisibility=hidden -Wl,-z,relro,-z,now -o libpaneless-lockcover.so paneless-lockcover-module.c \
  $(pkg-config --cflags gtk+-3.0) -lgtk-3 -lgdk-3 -lcairo -lgobject-2.0 -lglib-2.0 &&
objdump -T libpaneless-lockcover.so | grep -o 'GLIBC_[0-9.]*' | sort -uV | tail -n 1
