#!/usr/bin/env bash
# Run once in a fresh clone, before build.sh: puts back what git does not keep (empty folders, modes) and gets the Wine add-ons.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$HERE"
[ -e .git ] || { echo "this is not a git clone"; exit 1; }
# 755 for folders and programs, 644 for the rest, whatever the umask was while cloning
find . -path ./.git -prune -o -type d -exec chmod 755 {} +
git ls-files -s -z | sed -zn 's/^100644 [^\t]*\t//p' | xargs -0r chmod 644
git ls-files -s -z | sed -zn 's/^100755 [^\t]*\t//p' | xargs -0r chmod 755
while read -r kind mode path; do
  [ "$kind" != d ] || mkdir -p "$path"
  chmod "$mode" "$path"
done < repo/layout.txt
repo/fetch-wine-addons.sh
echo "ready: sudo ./build.sh path/to/xubuntu-26.04.1-desktop-amd64.iso output.iso"
