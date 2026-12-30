#!/bin/bash
# build-wine-look.sh SRC [JOBS]: build the files of wine-look-files.txt in a configured, patched source tree.
set -eu; SRC=$1; H=$(dirname "$(realpath "$0")"); . "$H/module-paths.sh"
t=$(grep -v '^#' "$H/wine-look-files.txt" | while read -r m; do paths "$m" | cut -f2; done)
cd "$SRC"
# Wine's makefiles do not follow headers of include/wine: what uses our own is built again when it changed
grep -rl --include='*.c' 'wine/paneless.h' dlls programs | while read -r c; do [ "$c" -nt include/wine/paneless.h ] || touch "$c"; done
make -j"${2:-$(nproc)}" tools/winebuild/winebuild
# the two files that switch between 64-bit, 32-bit and 16-bit code do without the stack probes, as in Wine's own builds; all others keep Ubuntu's switches
w=$(printf '%s\n' $t | grep -E '/wow64(cpu)?\.dll$' || true)
if [ -n "$w" ]; then
    f=$(sed -n 's/^x86_64_CFLAGS = //p' Makefile | sed 's/ -fstack-clash-protection//; s/ -fstack-protector-strong//')
    [ -f .wow64-plain ] || touch dlls/wow64/*.c dlls/wow64cpu/*.c
    make -j"${2:-$(nproc)}" x86_64_CFLAGS="$f" $w; touch .wow64-plain
fi
make -j"${2:-$(nproc)}" $t
