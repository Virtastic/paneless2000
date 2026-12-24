#!/bin/bash
# regenerate whatsthis2/patches from the staged copies (stage/<folder>/...) vs the current project tree
W2="$(cd "$(dirname "$0")/.." && pwd)"; P="$(dirname "$W2")"
cd "$W2/stage"
for f in $(find . -type f -name '*.py' | sed 's|^\./||'); do
  top=${f%%/*}
  (cd "$P" && diff -u --label "a/$f" --label "b/$f" "$f" "$W2/stage/$f") > "$W2/patches/$top-whatsthis2.patch"
done
cd "$P"; for p in "$W2"/patches/*.patch; do echo -n "$(basename $p): "; patch -p1 --dry-run -s < "$p" && echo clean; done
