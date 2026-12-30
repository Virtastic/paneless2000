#!/bin/bash
# Rename the version of our finished .debs so that a later Ubuntu security update sorts above it:
#   4.20.7-1+paneless2  ->  4.20.7-1build1+paneless2      ("+" sorts after letters: +paneless2 beats 1ubuntu0.1)
# No rebuild: only DEBIAN/control changes, the program files (data.tar) stay byte for byte the same.
# Versions that are fine already (...buildN+panelessN, ...ubuntuN+panelessN) are left alone; safe to run twice.
#   updatesafe/tools/security-safe-version.sh DIR      DIR = a debs/ folder; its SHA256SUMS is rewritten if there is one
# Needs only ar, tar, xz, zstd (no dpkg), so it runs on the build host too.
set -euo pipefail
D=$(cd "${1:?folder with .deb files}" && pwd)
T=$(mktemp -d); trap 'rm -rf -- "$T"' EXIT
n=0
for deb in "$D"/*+paneless*.deb; do
  [ -e "$deb" ] || continue
  w=$T/$((++n)); mkdir -p "$w/c"; (cd "$w" && ar x "$deb")
  tar -C "$w/c" -xf "$w"/control.tar.*
  old=$(sed -n 's/^Version: //p' "$w/c/control")
  base=${old%%+paneless*}
  if [[ ! $old =~ \+paneless || $base =~ (build|ubuntu)[0-9.]+$ ]]; then echo "ok       $(basename "$deb")"; continue; fi
  new=${base}build1+paneless${old#*+paneless}
  esc=$(printf '%s' "$old" | sed 's/[][\.*^$+/]/\\&/g; s/\\+/+/g')
  sed -i "s/$esc/$new/g" "$w/c/control"                # Version, and Depends on each other
  c=$(cd "$w" && ls control.tar.*); rm "$w/$c"
  tar -C "$w/c" --owner=0 --group=0 --numeric-owner --sort=name -caf "$w/$c" .
  out=$D/$(basename "$deb"); out=${out/"${old#*:}"/"${new#*:}"}
  [ "$out" != "$deb" ] || { echo "file name of $deb does not contain $old" >&2; exit 1; }
  (cd "$w" && rm -f new.deb && ar rcD new.deb debian-binary "$c" data.tar.*)
  mv "$w/new.deb" "$out"; rm "$deb"; echo "renamed  $(basename "$deb") -> $(basename "$out")"
done
[ ! -e "$D/SHA256SUMS" ] || (cd "$D" && sha256sum -- *.deb > SHA256SUMS)
