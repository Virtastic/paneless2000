#!/usr/bin/env bash
# Get the three Wine add-on packages that are too big for the repository, from Wine's own server, and check them
# against wine/ADDONS.sha256. Files that are there and right are not fetched again.
#   repo/fetch-wine-addons.sh [folder]      default: wine/rootfs/usr/share/wine
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TO="${1:-$HERE/wine/rootfs/usr/share/wine}"
while read -r sum file; do
  case "$file" in
    mono/wine-mono-*-x86.msi)   v="${file#mono/wine-mono-}";   url="https://dl.winehq.org/wine/wine-mono/${v%%-*}/${file#*/}" ;;
    gecko/wine-gecko-*.msi)     v="${file#gecko/wine-gecko-}"; url="https://dl.winehq.org/wine/wine-gecko/${v%%-*}/${file#*/}" ;;
    *) echo "unexpected line in ADDONS.sha256: $file"; exit 1 ;;
  esac
  if echo "$sum  $TO/$file" | sha256sum -c --status 2>/dev/null; then echo "ok, already there: $file"; continue; fi
  mkdir -p "$TO/${file%/*}"
  echo "fetching $url"
  curl -fsSL --proto '=https' --retry 3 -o "$TO/$file.part" "$url"
  echo "$sum  $TO/$file.part" | sha256sum -c --status || { echo "WRONG CHECKSUM, not used: $TO/$file.part"; exit 1; }
  chmod 644 "$TO/$file.part"
  mv "$TO/$file.part" "$TO/$file"
  echo "ok: $file"
done < "$HERE/wine/ADDONS.sha256"
