#!/bin/bash
# build-tests.sh: the three update files of the tests (1->2, 1+2->3, 1+2+3->made-up 4) into $W/serve; their release lists stay out of the project
H=$(cd "$(dirname "$0")" && pwd); W=${W:-/var/tmp/paneless-update}; M="$H/../../make-update"; I=/var/tmp/paneless-build/vm; export W2K_RELEASES=$W/rel; mkdir -p "$W/rel" "$W/out" "$W/serve"; cp -n "$H"/../../releases/*.xz "$W/rel/"
m() { r=$1; shift; "$M" --work "$W/work" --out "$W/serve/new.deb" "$@" > "$W/out/u$r.txt" && mv "$W/serve/new.deb" "$W/serve/Windows2000-Update-$r.deb"; grep -a MB "$W/out/u$r.txt" | tail -1; sha256sum "$W/serve/Windows2000-Update-$r.deb" | cut -c1-16; }
m 2 --release 2 1 $I/final12.iso; m 3 --release 3 1 2 $I/trial13.iso; m 4 --steps "$H/../steps4.json" --base "$(ls -d "$W"/work/trial13-*/lower)" 1 2 3 "$W/work/syn4"
