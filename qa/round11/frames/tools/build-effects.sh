#!/bin/bash
# build-effects.sh: libment2k-effects.so from this area's source, in the private build root (like animations/tools/build-so.sh, which gets -lXrender too)
A="$(cd "$(dirname "$0")/.." && pwd)"; P="$(cd "$A/../../.." && pwd)"; export W=/tmp/ment2k-scratch/r11-frames/bw; L=animations/rootfs/usr/local/lib/ment2k/effects
"$P/animations/tools/broot" bash -c "cd /p/qa/round11/frames/rootfs/$L && gcc -shared -fPIC -O2 -Wall \$(pkg-config --cflags gtk+-3.0) -o /w/libment2k-effects.so ment2k-effects-module.c \$(pkg-config --libs gtk+-3.0) -lX11 -lXext -lXrender -lpthread" && cp $W/libment2k-effects.so "$A/rootfs/$L/" && ls -l "$A/rootfs/$L/"
