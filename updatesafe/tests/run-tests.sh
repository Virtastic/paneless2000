#!/bin/bash
# LOWER=... [WORK=...] [WHITEOUTS=list] updatesafe/tests/run-tests.sh [quick]
# 1. image + current tree + updatesafe  2. repairs on a fake Pixelbook  3. (not "quick") today's real full upgrade,
# then a made-up LibreOffice/panel/plugin update by unattended-upgrades, fallback, start check, panel security fix.
# Needs network (Ubuntu archive), about 6 GB in WORK, and unprivileged user namespaces. Nothing outside WORK is written.
# WHITEOUTS: paths to delete first, if the layers were unpacked without root (whiteouts are lost then).
set -e
H=$(cd "$(dirname "$0")" && pwd); P=$(cd "$H/../.." && pwd); export WORK=${WORK:-/var/tmp/updatesafe-test}
S=$WORK/share; mkdir -p "$S"/{pk,lo,log,debs,panel,marco}; sb() { "$H/sandbox.sh" "$@"; }
cp "$H"/in-image/*.sh "$S/"; : > "$S/whiteouts.txt"; [ -z "$WHITEOUTS" ] || cp "$WHITEOUTS" "$S/whiteouts.txt"
for t in updatesafe office office-excel office-ppt office-word theme-fixes explorer branding deskmenu logon-browser/firefox logon-browser/greeter everyday; do
  [ -d "$P/$t/rootfs" ] || continue; mkdir -p "$S/stage/$t"; rsync -a --delete "$P/$t/rootfs" "$S/stage/$t/"
done
cp "$P"/hidpi2/marco/debs/*.deb "$S/marco/"; rm -f "$S"/panel/*.deb
for d in tray hidpi2; do ls "$P/$d"/xfce4-panel/debs/*.deb >/dev/null 2>&1 && cp "$P/$d"/xfce4-panel/debs/*.deb "$S/panel/" && break; done
bash "$H/../tools/security-safe-version.sh" "$S/panel"
cp "$P/rootfs/usr/local/sbin/pixelbook-setup" "$S/pixelbook-setup"
grep -q pin_speaker_ucm "$S/pixelbook-setup" || patch -s "$S/pixelbook-setup" "$P"/updatesafe/patches/0003-*.patch
for n in new t1 full t3 mk; do sb rm $n 2>/dev/null || true; done
echo "== build"; sb run new bash /mnt/apply.sh
sb run mk bash /mnt/packages.sh
echo "== repairs (fake Pixelbook)"; sb cp new t1; FAKEDMI=$H/dmi-eve sb run t1 bash /mnt/t1-repairs.sh
[ "$1" = quick ] && exit 0
echo "== today's real full upgrade"; sb cp new full; sb run full bash /mnt/full-upgrade.sh
echo "== LibreOffice, panel and plugin updates"; sb run mk bash /mnt/packages-libreoffice.sh; sb cp full t3
sb run t3 bash /mnt/t2-unattended.sh; sb run t3 bash /mnt/t3-libreoffice-panel.sh
