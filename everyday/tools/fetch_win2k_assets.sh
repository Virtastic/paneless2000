#!/bin/bash
# Download the original Windows 2000 Professional (SP4 slipstream) files used by the
# "everyday" component straight out of the archive.org ISO (archive.org serves single
# files from inside an ISO, so the 370 MB image is never downloaded) and expand them.
#
# usage: fetch_win2k_assets.sh <workdir>
# Then:  <venv python> -I build_assets.py <workdir> <everyday/rootfs>
set -euo pipefail
W=${1:?workdir}
mkdir -p "$W/dl"
cd "$W/dl"
B="https://archive.org/download/windows-2000-professional_202210/Windows%202000%20Professional.ISO/I386"
FILES=(
  WELCOME.EX_ WEBVW.DL_ SNDVOL32.EX_ BATMETER.DL_ POWERCFG.CP_ HHCTRL.OC_
  BLULAC16.BM_ COFFEEBN.BM_ FEATHER.BM_ GONEFISH.BM_ GRNSTONE.BM_ PRAIRIE.BM_
  RHODY.BM_ RVRSUMID.BM_ SANTAFE.BM_ BUBBLES.BM_ ZAPOTEC.BM_ LAYOUT.INF
)
for f in "${FILES[@]}"; do
  [ -s "$f" ] || curl -fsSL --retry 3 -m 300 -o "$f" "$B/$f"
done
sha256sum "${FILES[@]}" > ../SHA256SUMS
for f in "${FILES[@]}"; do
  case "$f" in *_) cabextract -q -L "$f" ;; esac   # MS-CAB "_" files -> lower-case originals
done
ls -la
