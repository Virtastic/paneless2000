#!/usr/bin/env bash
# Take the six Visual Basic 5/6 and MFC libraries that came with Windows 2000 from your own Windows 2000 CD (or its image) and check them
# against wine/RUNTIMES.sha256. They are Microsoft's: never put them in the repository. Without them the build works, but programs made with
# Visual Basic 6 or the old MFC then say that a library is missing, unless their Setup brings it.
#   wine/tools/get-runtimes.sh CD.iso|/path/to/cd        (Service Pack 4 files, 2003; needs 7z and cabextract)
set -euo pipefail
SRC="${1:?CD image or folder}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TO="$HERE/rootfs/usr/lib/paneless/wine/w2k"
T="$(mktemp -d)"; trap 'rm -rf "${T:?}"' EXIT
mkdir -p "$TO" "$T/cab" "$T/out"
while read -r sum file; do
  if echo "$sum  $TO/$file" | sha256sum -c --status 2>/dev/null; then echo "ok, already there: $file"; continue; fi
  c="${file%?}_"                                   # mfc42.dll is MFC42.DL_ on the CD
  if [ -d "$SRC" ]; then
    f="$(find "$SRC" -maxdepth 2 -iname "$c" -print -quit)"
    [ -n "$f" ] || { echo "not on this CD: $c"; exit 1; }
    cp "$f" "$T/cab/$c"
  else
    7z e -y -o"$T/cab" "$SRC" "I386/${c^^}" >/dev/null; mv "$T/cab/${c^^}" "$T/cab/$c"
  fi
  cabextract -q -L -d "$T/out" "$T/cab/$c"
  echo "$sum  $T/out/$file" | sha256sum -c --status || { echo "another version than expected, not used: $file"; exit 1; }
  install -m644 "$T/out/$file" "$TO/$file"; echo "ok: $file"
done < "$HERE/RUNTIMES.sha256"
