#!/bin/bash
# patches/ = the edited copies in work/ against the current tree; then a dry run, each alone and in sequence, on a private copy
P="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"; X=$P/oexpress; T=$(mktemp -d); mkdir -p "$X/patches"; rm -f "$X"/patches/*.patch
n=0; cd "$X" || exit 1
while read -r f; do
  case $f in work/*) b=apps2/rootfs/${f#work/};; *) b=${f#work-other/};; esac; cmp -s "$P/$b" "$f" && continue
  n=$((n+1)); mkdir -p "$T/a/$(dirname "$b")" "$T/b/$(dirname "$b")"; cp "$P/$b" "$T/a/$b"; cp "$f" "$T/b/$b"
  (cd "$T" && diff -u "a/$b" "b/$b" | sed -E '1,2s/\t.*//') >"$X/patches/$(printf %02d $n)-$(basename "$f" | tr . -).patch"
done < <(find work work-other -type f | sort)
for p in "$X"/patches/*.patch; do (cd "$P" && patch -p1 --dry-run <"$p" >/dev/null) && echo "ok alone: $(basename "$p") +$(grep -c '^+[^+]' "$p") -$(grep -c '^-[^-]' "$p")" || echo "FAILS: $p"; done
cp -r "$T/a" "$T/seq"; for p in "$X"/patches/*.patch; do (cd "$T/seq" && patch -p1 <"$p" >/dev/null) || echo "FAILS in sequence: $p"; done
diff -r "$T/seq" "$T/b" >/dev/null && echo "sequence gives the tested files"; rm -rf "$T"
