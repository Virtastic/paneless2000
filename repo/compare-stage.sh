#!/usr/bin/env bash
# compare-stage.sh PROJECT CLONE EMPTY-FOLDER: does a clone give build.sh exactly the files the project gives it?
# Runs only the "staging payload" part of each side's build.sh (plain copying, no root), then compares contents, modes, links, empty folders.
set -euo pipefail
stage() ( # source target
  HERE="$1"; ROOT="$2"; mkdir -p "$ROOT/tmp"
  part="$(sed -n '/^echo "== staging payload"/,/^rsync -a "\$HERE\/updatesafe/p' "$HERE/build.sh" | sed -e '/^for r in PANELESS chromebook/,/^done/d' -e '/\$WORK\/src\/Redmond97/d')"
  grep -q updatesafe <<<"$part" && ! grep -q '\$WORK' <<<"$part" || { echo "build.sh changed: adapt compare-stage.sh"; exit 1; }
  eval "$part" >/dev/null
  mkdir "$STAGE/_direct"      # read by build.sh itself, not staged
  cp -a "$HERE/build.sh" "$HERE/live/merge-dpkg.py" "$HERE/grub/iso" "$HERE/grub/theme/ntldr" "$STAGE/_direct/"
)
list() ( cd "$1/tmp/paneless-stage"
  find . -name __pycache__ -prune -o \( -type d -printf '%P\td %m\n' -o -type l -printf '%P\tl %l\n' -o -type f -printf '%P\tf %m\n' \) | LC_ALL=C sort > "$1/list"
  find . -name __pycache__ -prune -o -type f -print0 | LC_ALL=C sort -z | xargs -0 sha256sum > "$1/sums" )
OUT="$(realpath "$3")"; [ -z "$(ls -A "$OUT")" ] || { echo "$OUT is not empty"; exit 1; }
stage "$(realpath "$1")" "$OUT/project"; stage "$(realpath "$2")" "$OUT/clone"
list "$OUT/project"; list "$OUT/clone"
echo "staged: $(wc -l < "$OUT/project/sums") files in the project, $(wc -l < "$OUT/clone/sums") in the clone"
r=0; diff "$OUT/project/list" "$OUT/clone/list" || r=1; diff "$OUT/project/sums" "$OUT/clone/sums" || r=1
[ $r = 0 ] && echo "identical" || echo "DIFFERENT (see above: < project, > clone)"
exit $r
