#!/bin/bash
# Static smoke test of a PANELESS ISO: no mount, no root, no boot. About one minute.
# usage: static.sh [options] <iso>      options: --skip-hash  --json FILE  --max N  --only CHECKS  --tree DIR  --clean
#   --clean   remove the extracted files afterwards (they are kept, about 2 GB, so a second run is faster)
# exit code: 0 = pass (warnings allowed), 1 = at least one check failed, 2 = the test could not run
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BASE="${SMOKE_WORK:-/var/tmp/paneless-smoke}"
ISO="" ; CLEAN=0 ; ARGS=()
while [ $# -gt 0 ]; do
  case "$1" in
    -h|--help) sed -n '2,5p' "$0" | sed 's/^# \{0,1\}//'; exit 0;;
    --clean) CLEAN=1;;
    --json|--max|--only|--tree) ARGS+=("$1" "$2"); shift;;
    --*) ARGS+=("$1");;
    *) ISO="$1";;
  esac
  shift
done
[ -f "$ISO" ] || { echo "usage: static.sh [options] <iso>" >&2; exit 2; }
for t in xorriso unsquashfs readelf nm python3 sha256sum; do
  command -v "$t" >/dev/null || { echo "need $t" >&2; exit 2; }
done
ISO="$(realpath "$ISO")"
mkdir -p "$BASE" || exit 2
W="$BASE/static-$(basename "$ISO" .iso | tail -c 40)-$(stat -c '%s-%Y' "$ISO")"
# extractions of older ISOs (only folders this script made: they carry the marker file)
for d in "$BASE"/static-*/; do
  [ -f "$d/.paneless-smoke-static" ] && [ "${d%/}" != "$W" ] && rm -rf -- "$d"
done
free=$(df --output=avail -B1M "$BASE" | tail -1)
[ "$free" -ge 6000 ] || { echo "only ${free} MB free in $BASE, need 6000" >&2; exit 2; }
mkdir -p "$W" && touch "$W/.paneless-smoke-static"
echo "static smoke test: $(basename "$ISO")  ($(date -r "$ISO" '+%Y-%m-%d %H:%M'))"
PYTHONDONTWRITEBYTECODE=1 nice -n 5 python3 "$HERE/static_check.py" --work "$W" ${ARGS[@]+"${ARGS[@]}"} "$ISO"
rc=$?
[ "$CLEAN" = 1 ] && { cp "$W/static-result.json" "$BASE/static-result.json" 2>/dev/null; rm -rf -- "$W"; }
exit $rc
