#!/bin/bash
# overlay.sh OUT.tgz: every file of the image that changed since the last release (commit of repo/, today's project files), as an archive to unpack over a test machine that runs that release.
# Not in it: packages (chroot-setup.sh, PKG22), marco and panel debs, and what the build itself makes out of files (16-colour theme, python start lines).
set -euo pipefail
OUT=$(realpath -m "$1"); cd "$(dirname "$0")/../.."; R=/var/tmp/paneless-repo; BASE=${BASE:-cd52bf08}
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
git -C "$R" -c core.quotepath=off diff --name-only --diff-filter=ACMRT "$BASE" HEAD | grep "rootfs/" | grep -v '^qa/\|^winapps/\|^animations/marco' | while IFS= read -r f; do
  d="$T/${f#*rootfs/}"; mkdir -p "$(dirname "$d")"; rm -f "$d"; cp -a "$f" "$d"; done
# files and links only: a folder in the archive would give its own rights to the one of the machine (once / became 0700)
(cd "$T" && find . \( -type f -o -type l \) -print0 | tar czf "$OUT" --owner=0 --group=0 --null -T -); tar tzf "$OUT" | grep -vc '/$'
