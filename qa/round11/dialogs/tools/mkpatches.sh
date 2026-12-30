#!/bin/bash
# mkpatches.sh : rootfs/ against the untouched project -> patches/*.patch (one topic each, tools/topics.tsv) + BINARIES.txt, then checks that
# applying them in sequence to a copy of the untouched files gives exactly rootfs/
set -e; cd "$(dirname "$0")/.."; P=$PWD/../../..; T=$(mktemp -d /tmp/paneless-scratch/r11-dialogs/mk.XXXX)
mkdir -p "$T/a" "$T/b"; : > "$T/bin"; cp -a rootfs/. "$T/b/"; find "$T/b" -name __pycache__ -prune -exec rm -r {} +
(cd "$T/b"; find . -type l | sort | while read -r l; do printf 'link\tnew\t%s\t-> %s\n' "${l#./}" "$(readlink "$l")"; done) > "$T/links"
(cd "$T/b"; find . -type l -delete; find . -type d -empty -delete; find . -type f | sed 's,^\./,,' | sort) > "$T/all"
while read -r f; do [ -e "$P/$f" ] || continue; mkdir -p "$T/a/$(dirname "$f")"; cp -p "$P/$f" "$T/a/$f"; done < "$T/all"
rm -f patches/*; : > "$T/seen"
while IFS=$'\t' read -r name pats; do
  re="^($(tr '\t' '|' <<< "$pats"))\$"
  grep -E "$re" "$T/all" | grep -vxF -f "$T/seen" > "$T/part" || continue
  while read -r f; do
    echo "$f" >> "$T/seen"
    case $f in *.png|*.ttf|*.so|*.ico|*.wav) cmp -s "$T/a/$f" "$T/b/$f" || echo "$name	$([ -e "$T/a/$f" ] && echo changed || echo new)	$f	$(stat -c %a "$T/b/$f")" >> "$T/bin"; continue;; esac
    if [ -e "$T/a/$f" ]; then (cd "$T"; diff -u "a/$f" "b/$f" || true); else (cd "$T"; diff -u /dev/null "b/$f" | sed "2s,^+++ b/,+++ b/," || true); fi >> "patches/$name.patch"
  done < "$T/part"; [ -s "patches/$name.patch" ] || rm -f "patches/$name.patch"
done < tools/topics.tsv
grep -vxF -f "$T/seen" "$T/all" && { echo "!! files without a topic"; exit 1; }
{ echo "# Files a patch cannot carry: copy them from rootfs/ (same path) after the patches. topic, new or changed, path, mode"; cat "$T/bin" "$T/links"; } > patches/BINARIES.txt
cp -a "$T/a" "$T/c"; for p in patches/*.patch; do patch -p1 --dry-run -s -d "$T/c" < "$p"; patch -p1 -s -d "$T/c" < "$p"; echo "ok $p $(grep -c '^+++' "$p") files"; done
find "$T/c" -name '*.orig' | grep . && exit 1
while IFS=$'\t' read -r _ _ f _; do [ -n "$f" ] || continue; mkdir -p "$T/c/$(dirname "$f")"; cp -p "rootfs/$f" "$T/c/$f"; done < <(grep -v '^#\|^link' patches/BINARIES.txt)
diff -r "$T/c" "$T/b" && echo "patches + binaries = rootfs/ ($(wc -l < "$T/all") files)"; rm -rf "$T"
