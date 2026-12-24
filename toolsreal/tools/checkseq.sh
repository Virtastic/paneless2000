#!/bin/bash
# checkseq.sh     applies all patches one after another to a private copy of the files they touch, then compiles them
B=$(cd "$(dirname "$0")/.." && pwd); T=$(dirname "$B"); S=$B/work/seq; rm -rf "$S"; mkdir -p "$S"
grep -h '^--- a/' "$B"/patches/*.patch | sed 's/^--- a\///;s/\t.*//' | sort -u | while read -r f; do mkdir -p "$S/$(dirname "$f")"; cp "$T/$f" "$S/$f"; done
for p in "$B"/patches/*.patch; do
  patch -p1 --dry-run -s -d "$T" -i "$p" >/dev/null && a=ok || a=FAILS; patch -p1 -s -d "$S" -i "$p" && s=ok || s=FAILS
  echo "$(basename "$p"): alone $a, in sequence $s"; done
find "$S" -name '*.py' -exec python3 -c 'import sys; [compile(open(f).read(), f, "exec") for f in sys.argv[1:]]' {} + && echo "all compile"
find "$S" -name '*.orig' -o -name '*.rej'; rm -rf "$S"
