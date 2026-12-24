#!/bin/bash
# build-so.sh: the prebuilt module, with the image's own gcc and GTK (in the private build root)
H="$(cd "$(dirname "$0")" && pwd)"; W=/var/tmp/ment2k-anim; L=usr/local/lib/ment2k/effects
"$H/broot" bash -c "cd /p/animations/rootfs/$L && gcc -shared -fPIC -O2 -Wall \$(pkg-config --cflags gtk+-3.0) -o /w/libment2k-effects.so ment2k-effects-module.c \$(pkg-config --libs gtk+-3.0) -lX11 -lXext -lXrender -lpthread" && cp $W/libment2k-effects.so "$H/../rootfs/$L/" && ls -l "$H/../rootfs/$L/"
