#!/bin/bash
# make-patch.sh STOCK CHANGED: write patches/wine-*-paneless.patch and src/wine/tree/ again from two source trees, neither of them built in.
#   STOCK   = Ubuntu's source as "dpkg-source -x" leaves it
#   CHANGED = the same with our patch, copy-into-tree.sh and your changes (patch -p1 < somebody.patch, or edited by hand)
# A new module also needs its line in wine-look-files.txt. Then build as in INTEGRATION.md, "Wine updates".
set -eu; A=$(realpath "$1"); B=$(realpath "$2"); N=$(dirname "$(dirname "$(realpath "$0")")")
OUT=$N/patches/wine-10.0~repack-12ubuntu1-paneless.patch; T=$(mktemp -d); trap 'rm -rf "$T"' EXIT; mkdir "$T/a" "$T/b"
{ diff -rq --no-dereference -x .git -x .pc "$A" "$B" || true; } | sed -nE "s,^Files $A/(.*) and .* differ$,\1,p; s,^Only in $B(/?)([^:]*): (.*)$,\2/\3,p" | sed 's,^/,,' | while read -r f; do
    find "$B/$f" -type f -printf "$f/%P\n" | sed 's,/$,,'
done | while read -r f; do
    if [ "$(file -b --mime-encoding "$B/$f")" = binary ]; then install -D -m644 "$B/$f" "$N/src/wine/tree/$f"; continue; fi
    install -D "$B/$f" "$T/b/$f"; [ ! -e "$A/$f" ] || install -D "$A/$f" "$T/a/$f"
done
{ (cd "$T"; diff -ruN a b) || true; } | sed -E '/^diff /d; s/^((---|\+\+\+) [^\t]+)\t.*/\1/' > "$OUT"
echo "$(grep -c '^+++ ' "$OUT") files in the patch"
