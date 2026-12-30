#!/usr/bin/env bash
# Copy the project into its git clone, look at the changes, commit, push. Three separate steps:
#   repo/sync.sh                      copy + check + show what changed (nothing is committed)
#   repo/sync.sh commit "message"     the same, then commit
#   repo/sync.sh push                 push the commits (only if GitHub says the repository is private)
# The project folder itself is only read. What stays out: repo/gitignore.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CLONE="${CLONE:-/var/tmp/paneless-repo}"
REPO=Virtastic/paneless2000
BRANCH=windows-2000
[ ! -e "$HERE/.git" ] || { echo "run this from the project folder, not from a clone"; exit 1; }

# The user made the repository public on 2026-12-28 and decided to keep it so. Pushing the checked copy is fine; release.sh still stops.
private() { :; }

clone() {
  [ -d "$CLONE/.git" ] && return 0
  git clone -q "https://github.com/$REPO.git" "$CLONE"
  if git -C "$CLONE" rev-parse -q --verify "origin/$BRANCH" >/dev/null; then git -C "$CLONE" checkout -q "$BRANCH"
  else git -C "$CLONE" symbolic-ref HEAD "refs/heads/$BRANCH"; fi      # empty repository: the first commit makes the branch
  # no global git identity on this machine: GitHub's own no-reply address of the signed-in account
  if [ -z "$(git config --global user.email || true)" ]; then
    git -C "$CLONE" config user.name "$(gh api user --jq .login)"
    git -C "$CLONE" config user.email "$(gh api user --jq '"\(.id)+\(.login)@users.noreply.github.com"')"
  fi
}

sync() {
  clone
  [ "$(git -C "$CLONE" symbolic-ref --short HEAD)" = "$BRANCH" ] || { echo "$CLONE is not on $BRANCH"; exit 1; }
  for d in discordwin claudewin; do      # these two have parked branches: only their main belongs here
    [ ! -d "$HERE/$d/.git" ] || [ "$(git -C "$HERE/$d" symbolic-ref --short HEAD)" = main ] || { echo "$d is not on its main branch: stopped"; exit 1; }
  done
  # -c: compare contents, because the clone's copies of some files are rewritten below. "P" = never delete these in the clone.
  rsync -rlpc --delete --filter='P /.git' --filter='P *.msi' --exclude-from="$HERE/repo/gitignore" --exclude-from="$HERE/repo/unfinished" "$HERE/" "$CLONE/"
  cp "$HERE/repo/README.md" "$HERE/repo/NOTICE.md" "$HERE/repo/LICENSE" "$CLONE/"      # GitHub looks for them at the top
  mkdir -p "$CLONE/.github" && cp -r "$HERE/repo/github/." "$CLONE/.github/"                 # contributing, security, forms for issues
  cp "$HERE/repo/gitignore" "$CLONE/.gitignore"
  cp "$HERE/repo/gitattributes" "$CLONE/.gitattributes"
  # git keeps neither empty folders nor modes other than 644/755: written down here, repo/prepare-clone.sh puts them back
  ( cd "$CLONE" && find . -path ./.git -prune -o -path '*rootfs*' \( -type d -empty -printf 'd %m %P\n' -o -type f ! -perm 644 ! -perm 755 -printf 'f %m %P\n' \) | sort ) > "$CLONE/repo/layout.txt"
  python3 -I "$HERE/repo/clean-paths.py" "$HERE" "$CLONE"
  # rsync leaves ignored files alone, also those an older sync had put there: take them out of the clone and out of git
  git -C "$CLONE" ls-files -z -ci --exclude-standard | xargs -0 -r git -C "$CLONE" rm -q -f --
  git -C "$CLONE" add -A
  python3 -I "$HERE/repo/check.py" "$CLONE"
  python3 -I "$HERE/repo/checklinks.py" "$CLONE"
  git -C "$CLONE" -c core.quotePath=false status --short | sed -n '1,60p'
  git -C "$CLONE" diff --cached --shortstat
}

case "${1:-sync}" in
  sync) sync ;;
  commit) [ -n "${2:-}" ] || { echo 'give a message: repo/sync.sh commit "message"'; exit 1; }
    sync; git -C "$CLONE" diff --cached --quiet && { echo "nothing to commit"; exit 0; }
    git -C "$CLONE" commit -q -m "$2" -m "Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>"; git -C "$CLONE" log --oneline -1 ;;
  push) python3 -I "$HERE/repo/check.py" "$CLONE"; private; git -C "$CLONE" push -u origin "$BRANCH" ;;      # never forced
  *) sed -n '2,7p' "$0"; exit 1 ;;
esac
