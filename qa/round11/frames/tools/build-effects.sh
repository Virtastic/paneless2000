#!/bin/bash
# build-effects.sh: libpaneless-effects.so from this area's source, in the private build root (like animations/tools/build-so.sh, which gets -lXrender too)
A="$(cd "$(dirname "$0")/.." && pwd)"; P="$(cd "$A/../../.." && pwd)"; export W=/tmp/paneless-scratch/r11-frames/bw; L=animations/rootfs/usr/local/lib/paneless/effects
"$P/animations/tools/broot" bash -c "cd /p/qa/round11/frames/rootfs/$L && gcc -shared -fPIC -O2 -Wall \$(pkg-config --cflags gtk+-3.0) -o /w/libpaneless-effects.so paneless-effects-module.c \$(pkg-config --libs gtk+-3.0) -lX11 -lXext -lXrender -lpthread" && cp $W/libpaneless-effects.so "$A/rootfs/$L/" && ls -l "$A/rootfs/$L/"
