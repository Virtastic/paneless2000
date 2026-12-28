#!/bin/bash
# build.sh OUT : needs gcc-mingw-w64-i686-win32 and binutils-mingw-w64-i686 (Ubuntu, universe). The .rsrc section has to be the last one: iexpress.py puts the package into it.
set -e
cd "$(dirname "$0")"
H=i686-w64-mingw32
$H-windres stub.rc stub-rc.o
$H-gcc -Os -Wall -fno-builtin -fno-stack-protector -fno-asynchronous-unwind-tables -mno-stack-arg-probe -nostdlib -static -s -mwindows -Wl,--entry,_start@0 -Wl,--disable-dynamicbase \
  -Wl,--disable-reloc-section -Wl,--major-os-version,5,--minor-os-version,0,--major-subsystem-version,5,--minor-subsystem-version,0 -Wl,--no-insert-timestamp \
  -Wl,--build-id=none -o "$1" stub.c stub-rc.o -lsetupapi -lshell32 -lole32 -ladvapi32 -luser32 -lkernel32
rm -f stub-rc.o
$H-objdump -h "$1" | grep -E "^ +[0-9]"
