#!/bin/bash
# real-tahoma-bold.sh: Windows programs get the real Windows 2000 Tahoma Bold. As root, once, when the image is built or updated; idempotent.
# Wine's own tahomabd.ttf is bold only in its small bitmaps: larger text (every installer title at 2x) came out light with wide gaps. Wine
# prefers its file because of a higher version number, so it is diverted (the package keeps updating the diverted copy) and the real one linked.
set -e
F=/usr/share/wine/fonts/tahomabd.ttf; REAL=/usr/share/fonts/truetype/paneless-win2k/tahomabd.ttf; AWAY=/usr/share/wine/tahomabd-clone.ttf
[ -f "$REAL" ] || { echo "no $REAL: nothing changed" >&2; exit 0; }
if [ "$(dpkg-divert --truename "$F")" != "$AWAY" ]; then       # not in the fonts folder: Wine reads every file there
  how=--rename                                                 # an update may have put the link or the moved file there already
  if [ -L "$F" ] || [ -e "$AWAY" ]; then how=--no-rename; fi
  dpkg-divert --local $how --divert "$AWAY" "$F" >/dev/null
fi
ln -sfn ../../fonts/truetype/paneless-win2k/tahomabd.ttf "$F"
