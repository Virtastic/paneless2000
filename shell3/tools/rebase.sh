#!/bin/bash
# rebase.sh: three-way merge tree changes into work/, then make the current tree the new base/
FD="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; P="$(dirname "$FD")"; rc=0
cd "$FD/base" && while IFS= read -r f; do f="${f#./}"
  [ -e "$P/$f" ] || { echo "GONE $f"; rc=1; continue; }
  cmp -s "$f" "$P/$f" && continue
  if git merge-file -q "$FD/work/$f" "$f" "$P/$f"; then cp -a "$P/$f" "$f"; echo "rebased $f"
  else echo "CONFLICT $f"; rc=1; fi
done < <(find . -type f)
[ $rc = 0 ] && echo "base = current tree"; exit $rc
