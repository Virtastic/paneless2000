#!/bin/bash
# Regenerate logon-browser/screenshots/: greeter (mock mode, Xvfb) next to real Win2K captures.
set -euo pipefail
here=$(cd "$(dirname "$0")/.." && pwd); ref=$here/../../assets/reference; out=$here/../screenshots
PY=${PY:-python3}
mkdir -p "$out"; t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
for s in logon collapsed error shutdown list welcome wait; do "$here/tools/shoot.sh" 800x600 1 $s "$out/greeter-800x600-1x-$s.png" 2>/dev/null; done
"$here/tools/shoot.sh" 640x480 1 logon "$t/640.png" 2>/dev/null
for s in logon error shutdown; do "$here/tools/shoot.sh" 2400x1600 2 $s "$out/greeter-2400x1600-2x-$s.png" 2>/dev/null; done
# side by side: real Win2K (left) | PANELESS greeter (right)
magick "$ref/toasty-w2klogon.png" "$t/640.png" +append "$out/compare-toasty-w2klogon-640x480.png"
magick "$ref/gbg-login.png" "$out/greeter-800x600-1x-logon.png" +append "$out/compare-gbg-login-800x600.png"
magick "$out/greeter-800x600-1x-shutdown.png" -crop 417x269+191+165 +repage "$t/sd.png"
magick "$ref/gbg-shutdownwindow.png" "$t/sd.png" +append -scale 200% "$out/compare-gbg-shutdownwindow-2x-zoom.png"
$PY "$here/tools/compare.py" "$ref/gbg-login.png" "$out/greeter-800x600-1x-logon.png" 191,114,608,370 "$out/diff-logon-dialog-real-vs-greeter-vs-diff.png" 2
# 2x panel vs the real dialog pixel-doubled
magick "$ref/gbg-login.png" -crop 417x256+191+114 +repage -scale 200% "$t/r2.png"
magick "$out/greeter-2400x1600-2x-logon.png" -crop 834x512+783+361 +repage "$t/g2.png"
magick "$t/r2.png" "$t/g2.png" +append "$out/compare-2x-real-doubled-vs-native.png"
