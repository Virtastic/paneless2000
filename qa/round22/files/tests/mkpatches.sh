#!/bin/bash
# mkpatches.sh: rootfs/ against the project -> patches/NAME.patch, and the check that they apply; pictures and .mo files have to be copied
cd "$(dirname "$0")/.."; F=$PWD; P=$F/../../..; T=$(mktemp -d); rm -f patches/*
part() { case $1 in
  ./syserr/*) echo 04-syserr;; *quota*|*dskquoui*|*driveprops*|*shellnet*pages.py) echo 02-quota;; ./systools/*) echo 03-backup;; *) echo 01-efs;; esac; }
cd rootfs; find . -type f | sort | while read -r f; do n=$(part "$f")
  case $f in *.png|*.mo) printf '%s\t%s\n' "$n" "${f#./}" >> ../patches/BINARIES.txt; continue;; esac
  mkdir -p "$T/$n/a/$(dirname "$f")" "$T/$n/b/$(dirname "$f")"; [ -e "$P/$f" ] && cp "$P/$f" "$T/$n/a/$f"; cp "$f" "$T/$n/b/$f"; done
mkdir -p "$T/05-update/a/update/target" "$T/05-update/b/update/target"; cp "$P/update/target/engine.py" "$T/05-update/a/update/target/"; cp "$F/update/target/engine.py" "$T/05-update/b/update/target/"
for n in "$T"/*; do (cd "$n"; diff -ruN a b > "$F/patches/$(basename "$n").patch"); done
cd "$P"; for p in "$F"/patches/*.patch; do patch -p1 --dry-run < "$p" > "$T/log" && echo "ok $(basename "$p") $(wc -l < "$p")" || { echo "!! $p"; cat "$T/log"; }; done; rm -r "$T"
