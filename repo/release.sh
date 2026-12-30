#!/usr/bin/env bash
# Put a tested ISO on the Releases page. Two steps, so nobody sees half a release:
#   repo/release.sh draft ISO UPDATE.deb [NOTES.md]   split, upload as a draft (only people who may push see a draft)
#   repo/release.sh publish                           compare the draft's files with the local ones, then show it to everyone with access
#   repo/release.sh split ISO [UPDATE.deb]            only make the files, upload nothing
# Windows Update on installed machines looks for latest.json and UPDATE.deb.sig of the newest release. Both are made here when the owner's key
# exists (SIGNKEY, qa/round23/servicepack/OWNER.md); without it a release goes up as before and is opened by hand. CHANGES=FILE: what is new, plain text.
# GitHub takes files below 2 GiB, so the ISO goes up in parts. The number comes from update/RELEASE.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REPO=Virtastic/paneless2000; BRANCH=windows-2000
N="$(cat "$HERE/update/RELEASE")"; TAG="release-$N"; NAME=paneless2000-amd64.iso
OUT="${OUT:-/var/tmp/paneless-release/$TAG}"
SIGNKEY="${SIGNKEY:-$HOME/.ssh/windows2000-update}"; SIGNERS="${SIGNERS:-$HERE/winupdate/rootfs/usr/share/paneless/update-signers}"

offer() { # UPDATE.deb (already in OUT): UPDATE.deb.sig and latest.json beside it
  local deb="$OUT/$(basename "$1")"
  [ -f "$SIGNKEY" ] || { echo "no signing key ($SIGNKEY): this release will not be offered by Windows Update"; return 0; }
  [ -s "$SIGNERS" ] || { echo "$SIGNERS is missing: installed machines could not check the signature"; exit 1; }
  [ "$(dpkg-deb -f "$deb" Version)" = "$N" ] || { echo "$deb is not release $N"; exit 1; }
  ssh-keygen -q -Y sign -n windows2000-update -f "$SIGNKEY" "$deb"
  ssh-keygen -q -Y verify -f "$SIGNERS" -I windows-2000 -n windows2000-update -s "$deb.sig" < "$deb" || { echo "the machines would refuse this signature: SIGNERS holds another key"; exit 1; }
  python3 -I - "$N" "$deb" "${CHANGES:-}" > "$OUT/latest.json" <<'PY'
import hashlib, json, os, sys
n, deb, changes = int(sys.argv[1]), sys.argv[2], sys.argv[3]
with open(deb, 'rb') as f: digest = hashlib.file_digest(f, 'sha256').hexdigest()
print(json.dumps({'release': n, 'file': os.path.basename(deb), 'size': os.path.getsize(deb), 'sha256': digest, 'changes': open(changes, encoding='utf-8').read()[:4000] if changes else ''}))
PY
}

private() { # the repository is public since 2026-12-28: every release needs the owner's yes, given as APPROVED=N for this one number
  [ "${APPROVED:-}" = "$N" ] || [ "$(gh repo view "$REPO" --json visibility --jq .visibility)" = PRIVATE ] || { echo "$REPO is not PRIVATE: stopped (ask the owner, then APPROVED=$N)"; exit 1; }; }

parts() { # ISO [UPDATE.deb]
  [ -s "$1" ] || { echo "no such ISO: $1"; exit 1; }
  mkdir -p "$OUT"; rm -f "$OUT/$NAME".part* "$OUT/SHA256SUMS" "$OUT"/*.deb "$OUT"/*.deb.sig "$OUT/latest.json"
  split -b 1900M --numeric-suffixes=1 -a 1 "$1" "$OUT/$NAME.part"
  local whole; whole="$(sha256sum < "$1" | cut -d' ' -f1)"
  [ "$(cat "$OUT/$NAME".part* | sha256sum | cut -d' ' -f1)" = "$whole" ] || { echo "the parts do not give the ISO back"; exit 1; }
  if [ -n "${2:-}" ]; then
    case "$2" in *Update-"$N".deb) ;; *) echo "$2 is not update $N"; exit 1 ;; esac
    cp "$2" "$OUT/"; offer "$2"
  fi
  ( cd "$OUT"; echo "$whole  $NAME"; sha256sum "$NAME".part* $(ls -- *.deb *.deb.sig latest.json 2>/dev/null || true) ) > "$OUT/.sums"; mv "$OUT/.sums" "$OUT/SHA256SUMS"
  ls -l "$OUT"; cat "$OUT/SHA256SUMS"
}

case "${1:-}" in
  split) parts "${2:?ISO}" "${3:-}" ;;
  draft)
    private; [ -f "${3:?UPDATE.deb}" ] || { echo "no such update: $3"; exit 1; }
    ! gh release view "$TAG" -R "$REPO" >/dev/null 2>&1 || { echo "$TAG exists already"; exit 1; }
    parts "${2:?ISO}" "$3"
    { [ -z "${4:-}" ] || { cat "$4"; echo; }
      echo '### Download'; echo
      echo "The ISO comes in two parts because GitHub takes files up to 2 GB. Get both parts and \`SHA256SUMS\`, then join them:"; echo
      echo '```bash'; echo "cat $NAME.part1 $NAME.part2 > $NAME"; echo "sha256sum $NAME"; echo '```'; echo
      echo "On Windows: \`copy /b $NAME.part1 + $NAME.part2 $NAME\`"; echo
      echo "Checksum of the joined ISO: \`$(head -1 "$OUT/SHA256SUMS" | cut -d' ' -f1)\`"; echo
      echo "**Already installed?** You only need \`$(basename "$3")\`."; echo
      echo "Made by Virtastic. Not affiliated with, sponsored or endorsed by Microsoft. See NOTICE.md."
    } > "$OUT/notes.md"
    gh release create "$TAG" -R "$REPO" --draft --target "$BRANCH" --title "Paneless 2000, release $N" --notes-file "$OUT/notes.md" "$OUT/$NAME".part* "$3" "$OUT/SHA256SUMS" $(ls -- "$OUT"/*.deb.sig "$OUT/latest.json" 2>/dev/null || true) ;;
  publish)
    private
    gh release view "$TAG" -R "$REPO" --json assets --jq '.assets[] | "\(.digest // "" | sub("sha256:"; ""))  \(.name)"' | sort -k2 > "$OUT/.online"
    ( cd "$OUT"; sha256sum "$NAME".part* ./*.deb SHA256SUMS $(ls -- ./*.deb.sig latest.json 2>/dev/null || true) | sed 's,  \./,  ,' | sort -k2 ) > "$OUT/.local"
    cmp "$OUT/.online" "$OUT/.local" || { echo "the draft's files are not the local ones: not published"; exit 1; }
    gh release edit "$TAG" -R "$REPO" --draft=false --latest ;;
  *) sed -n '2,8p' "$0"; exit 1 ;;
esac
