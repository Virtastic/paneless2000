#!/bin/bash
# mkall.sh: rebuild every patch from base/ -> work/, then dry-run each alone and all in sequence (on a copy)
FD="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; P="$(dirname "$FD")"; cd "$FD"
one() { local out="patches/$1"; shift; : > "$out"; for f; do diff -u --label "a/$f" --label "b/$f" "base/$f" "work/$f" >> "$out"; done; true; }
SM=startmenu/rootfs; S2=shell2/rootfs/usr/lib/paneless-shell2; C2=cpl2/rootfs; EX=explorer/rootfs/usr/lib/paneless-explorer; CPL=apps/rootfs/usr/local/bin/paneless-cpl
one 01-startmenu-personalized-columns-lists-small-icons.patch $SM/usr/local/bin/paneless-startmenu $SM/usr/share/paneless/startmenu/startmenu.css $SM/etc/paneless/startmenu.conf $S2/taskbar.py
one 02-logoff-dialog-layout.patch sounds/rootfs/usr/local/lib/paneless/shutdown-dialog.py
one 03-groupbox-single-line.patch theme-fixes/rootfs/usr/share/themes/PANELESS/gtk-3.0/paneless-fixes.css
one 04-folder-options-and-check-lists.patch $S2/w2kui.py $S2/folderoptions.py; python3 tools/hunks.py $CPL 1 2 >> patches/04-folder-options-and-check-lists.patch
one 05-search-pane-help-button-indexing.patch $S2/search.py
one 06-command-prompt-paths-help-syntax.patch cmd/rootfs/usr/share/paneless/cmd/cmdrc cmd/rootfs/usr/local/lib/paneless/cmd/wincmd $EX/shellns.py $EX/explorer.py
one 07-console-block-selection.patch cmd/rootfs/usr/local/bin/paneless-console
one 08-mouse-keyboard-original-pages.patch $C2/usr/lib/paneless/cpl2/w2kdlg.py $C2/usr/lib/paneless/cpl2/mouse.py $C2/usr/lib/paneless/cpl2/intl.py $C2/usr/local/bin/paneless-cpl2; python3 tools/hunks.py $CPL -1 -1 >> patches/08-mouse-keyboard-original-pages.patch
one 09-control-panel-no-stock-windows.patch; python3 tools/hunks.py $CPL 3 -2 >> patches/09-control-panel-no-stock-windows.patch
one 10-web-view-title-weight.patch $EX/w2kdraw.py $EX/chrome.py
one 11-control-panel-hidden-files.patch $EX/model.py
H=everyday/rootfs/usr/share/paneless/help; one 12-help-contents-and-look.patch everyday/rootfs/usr/local/bin/paneless-help $H/contents.txt $H/topics/start.htm $H/topics/w2khelp.css
echo "== alone"; for p in patches/*.patch; do (cd "$P" && patch -p1 --dry-run -s < "$FD/$p") && echo "ok $(basename $p)" || echo "FAIL $(basename $p)"; done
echo "== in sequence"; T=$(mktemp -d "${TMPDIR:-/tmp/paneless-scratch}/seq.XXXX")
for f in $(grep -h '^--- a/' patches/*.patch | sed 's|^--- a/||; s|\t.*||' | sort -u); do mkdir -p "$T/$(dirname $f)"; cp "$P/$f" "$T/$f"; done
for p in patches/*.patch; do (cd "$T" && patch -p1 -s < "$FD/$p") && echo "ok $(basename $p)" || echo "FAIL $(basename $p)"; done
for f in $(cd "$T" && find . -type f ! -name '*.orig' ! -name '*.rej'); do cmp -s "$T/$f" "work/$f" || echo "differs from work/: $f"; done
rm -rf "$T"
