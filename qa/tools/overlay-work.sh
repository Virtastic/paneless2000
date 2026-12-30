#!/bin/bash
# overlay-work.sh OUT.tgz [TAG]: like overlay.sh, but from the files as they lie here now, before a commit: everything that differs from the last commit of the repository's clone. With TAG (release-21) everything since that release.
# Parts are laid over each other in the order of chroot-setup.sh. Packages, marco and panel debs and what the build makes itself are not in it.
set -euo pipefail
OUT=$(realpath -m "$1"); BASE=${2:-HEAD}; cd "$(dirname "$0")/../.."; R=/var/tmp/paneless-repo
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT; mkdir "$T/f"
cp "$R/.git/index" "$T/index"; export GIT_INDEX_FILE=$T/index
g() { git --git-dir="$R/.git" --work-tree="$PWD" -c core.quotepath=off -c core.excludesFile="$PWD/repo/gitignore" "$@"; }
{ g diff --name-only --diff-filter=ACMRT "$BASE"; g ls-files -o --exclude-standard; } | grep "rootfs/" | grep -v '^qa/\|^winapps/\|^animations/marco\|__pycache__\|\.git/' | sort -u > "$T/list"
{ echo rootfs/; sed -n 's|.*cp -a "\$S/\([^"]*rootfs\)/\."* .*|\1/|p; s|.*cp -a "\$S/\([^"]*rootfs\)/\." .*|\1/|p' chroot-setup.sh | awk '!s[$0]++'; } > "$T/order"
while IFS= read -r f; do
  p=${f%%rootfs/*}rootfs/; n=$(grep -nxF "$p" "$T/order" | head -1 | cut -d: -f1 || true); printf '%03d\t%s\n' "$([ "$p" = branding/rootfs/ ] && echo 10 || echo "${n:-900}")" "$f"; done < "$T/list" | sort > "$T/sorted"
while IFS=$'\t' read -r _n f; do d="$T/f/${f#*rootfs/}"; mkdir -p "$(dirname "$d")"; rm -f "$d"; cp -a "$f" "$d"; done < "$T/sorted"
(cd "$T/f" && find . \( -type f -o -type l \) -print0 | tar czf "$OUT" --owner=0 --group=0 --mode='u=rwX,go=rX' --null -T -)
grep -c . "$T/sorted"; grep '^900' "$T/sorted" | sed 's/rootfs.*//' | sort | uniq -c
