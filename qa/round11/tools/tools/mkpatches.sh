#!/bin/bash
# mkpatches.sh : text patches (one topic each) from rootfs/ against the untouched project, FILES.txt for the pictures,
# then a trial: all patches in sequence onto a copy of the touched files, result must equal rootfs/
set -e
cd "$(dirname "$0")/.."; T=$PWD; P=$(cd ../../..; pwd); D=$T/patches
A=admintools/rootfs/usr/local/lib/paneless/admintools; Y=systools/rootfs/usr/lib/paneless-systools
rm -f "$D"/*.patch
topic() { local n=$1; shift; : > "$D/$n.patch"
  for f in "$@"; do [ -e "rootfs/$f" ] || continue; local old=$P/$f; [ -e "$old" ] || old=/dev/null
    diff -u --label "$([ "$old" = /dev/null ] && echo /dev/null || echo "a/$f")" --label "b/$f" "$old" "rootfs/$f" >> "$D/$n.patch" || true; done
  [ -s "$D/$n.patch" ] || rm "$D/$n.patch"; }
topic 01-consoles-lists-and-sheets $A/w2klist.py $A/w2kui.py $A/mmc.py admintools/tools/build_icons.py
topic 01b-event-viewer $A/snap_events.py
topic 02-services $A/snap_services.py
topic 03-system-information $A/snap_sysinfo.py admintools/rootfs/usr/share/paneless/cpl2/dlg/msinfo32/DIALOG_970.txt
topic 04-device-manager $A/snap_devmgr.py
topic 05-registry-editor $A/regedit.py
topic 06-explorer-web-pane explorer/rootfs/usr/lib/paneless-explorer/chrome.py explorer/rootfs/usr/lib/paneless-explorer/w2kdraw.py
topic 06z-pane-paragraphs shellfolders/rootfs/usr/lib/paneless-explorer/shellfolders.py
topic 07-folder-options shell2/rootfs/usr/lib/paneless-shell2/folderoptions.py
topic 08-backup-wizards $Y/bkwizard.py $Y/ntbackup.py $Y/st_common.py $Y/w2kui.py
topic 09-disk-management $A/snap_disk.py $A/diskpages.py $A/volumes.py
topic 10-sharing-page shellnet/rootfs/usr/lib/paneless/cpl2/sharing.py
topic 11-certificates $A/snap_certs.py $A/certwiz.py $A/owncerts.py
topic 12-computer-management $A/snap_compmgmt.py $A/snap_misc.py $A/main.py
topic 13-dxdiag-tests $A/dxdiag.py $A/dxtest.py admintools/rootfs/usr/share/paneless/cpl2/dlg/dxdiag/DIALOG_117.txt
C=cpl2/rootfs/usr; topic 14-program-defaults $C/lib/paneless/cpl2/progdefaults.py $C/lib/paneless/cpl2/appwiz.py $C/local/bin/paneless-cpl2
topic 15-server-addresses explorer/rootfs/usr/lib/paneless-explorer/explorer.py explorer/rootfs/usr/lib/paneless-explorer/fileops.py explorer/rootfs/usr/lib/paneless-explorer/model.py explorer/rootfs/usr/lib/paneless-explorer/shellns.py explorer/rootfs/usr/share/applications/paneless-explorer.desktop linuxapps/rootfs/etc/xdg/xfce-mimeapps.list
topic 16-performance-toolbar toolsreal/rootfs/usr/local/lib/paneless/admintools/snap_perf.py
[ -f tools/topics.sh ] && . tools/topics.sh
# pictures and other files without a text patch
: > "$D/FILES.txt"; covered=$(cat "$D"/*.patch | sed -n 's|^+++ b/||p')
(cd rootfs; find . -name __pycache__ -prune -o -type f -print | sed 's|^\./||' | sort) | while read -r f; do
  cmp -s "rootfs/$f" "$P/$f" && continue; grep -qxF "$f" <<< "$covered" && continue
  echo "$([ -e "$P/$f" ] && echo replace || echo new)	$f" >> "$D/FILES.txt"; done
W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
for f in $covered; do [ -e "$P/$f" ] && install -D -m644 "$P/$f" "$W/$f" || true; done
for p in "$D"/*.patch; do (cd "$W"; patch -s -p1 --dry-run < "$p" && patch -s -p1 --no-backup-if-mismatch < "$p") || { echo "FAILS: $p"; exit 1; }; done
for f in $covered; do cmp "$W/$f" "rootfs/$f"; done
for p in "$D"/*.patch; do echo "$(basename "$p") $(grep -c '^[+-][^+-]' "$p") lines"; done; grep -v '\.png$' "$D/FILES.txt" || true; echo "$(wc -l < "$D/FILES.txt") pictures"
