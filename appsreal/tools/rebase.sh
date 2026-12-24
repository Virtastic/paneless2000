#!/bin/bash
# rebase.sh ORIG TREE: files that somebody else changed in the project since they were copied get our changes put on top of the new version
O=$1; T=$2; P="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
(cd "$O" && find . -type f) | while read -r f; do
  cmp -s "$O/$f" "$P/$f" && continue
  diff -u "$O/$f" "$T/$f" > "$O/../rb.diff"; cp -p "$P/$f" "$O/../rb.new"
  if [ ! -s "$O/../rb.diff" ] || patch -s "$O/../rb.new" < "$O/../rb.diff"; then cp -p "$P/$f" "$O/$f"; cat "$O/../rb.new" > "$T/$f"; echo "rebased $f"; else echo "CONFLICT $f"; fi
done
