#!/bin/bash
# build.sh: shellmenu64.exe and shellmenu32.exe -> out/ (in a machine with mingw-w64)
cd "$(dirname "$0")" && mkdir -p out && set -e
for a in x86_64:64 i686:32; do
  ${a%:*}-w64-mingw32-gcc -O2 -s -Wall -mwindows -o out/shellmenu${a#*:}.exe shellmenu.c -lole32 -luuid -lshell32 -lgdi32
done
ls -la out
