#!/bin/bash
# refresh the working copies from the current tree and replay the edits (tools/edits/edit*.py), then rebuild the deskmenu .so
S=/tmp/paneless-scratch; W=$S/keys-t/work; P="$(cd "$(dirname "$0")/../.." && pwd)"
(cd $W/a && find . -type f) | while read -r f; do cp -a "$P/$f" "$W/a/$f"; mkdir -p "$W/b/$(dirname "$f")"; cp -a "$P/$f" "$W/b/$f"; done
for e in 0 1 2 3; do python3 "$P/keys/tools/edits/edit$e.py" $W/b || exit 1; done
for f in explorer views fileops; do python3 -c "import ast,sys; ast.parse(open(sys.argv[1]).read())" $W/b/explorer/rootfs/usr/lib/paneless-explorer/$f.py || exit 1; done
cd $W/b/deskmenu/rootfs/usr/local/lib/paneless/deskmenu && gcc -shared -fPIC -O2 -Wall -Wno-unused-but-set-variable $(pkg-config --cflags gtk+-3.0) -o libpaneless-deskmenu.so paneless-deskmenu-module.c $(pkg-config --libs gtk+-3.0) -ldl && echo rebased
