#!/bin/bash
# inside the sandbox: turn the shipped image into "image built with updatesafe" the way chroot-setup.sh will
set -e
S=/tmp/paneless-stage; mkdir -p $S; cp -a /mnt/stage/. $S/; chown -R -h root:root $S
cd /; while IFS= read -r f; do rm -rf -- "/$f"; done < /mnt/whiteouts.txt
rm -f /etc/apt/sources.list.d/cdrom.sources
printf '#!/bin/sh\nexit 101\n' >/usr/sbin/policy-rc.d; chmod +x /usr/sbin/policy-rc.d
for f in menubar/menubar.xml toolbar/standardbar.xml toolbar/textobjectbar.xml statusbar/statusbar.xml; do   # as chroot-setup.sh
  M=/usr/lib/libreoffice/share/config/soffice.cfg/modules/swriter; dpkg-divert --local --rename --divert $M/$f.libreoffice --add $M/$f >/dev/null; done
for t in office office-excel office-ppt office-word; do cp -a $S/$t/rootfs/. /; done
apt-get install -y -qq --allow-downgrades --allow-change-held-packages /mnt/marco/*.deb /mnt/panel/*.deb 2>&1 | grep -E '^(E|W)' || true
apt-mark hold marco marco-common libmarco-private2 xfce4-panel libxfce4panel-2.0-4
install -m755 /mnt/pixelbook-setup /usr/local/sbin/pixelbook-setup
cp -a "$S/updatesafe/rootfs/." /
rm -f /etc/apt/apt.conf.d/99paneless-notepad
systemctl enable paneless-reapply.timer paneless-oe-update.timer 2>&1 | tail -2
/usr/local/sbin/paneless-reapply --build --stage "$S" --since 1   # unpacked layers have new dates
rm -rf $S
echo "holds: $(apt-mark showhold | xargs)"; cat /etc/apt/preferences.d/paneless-own-builds
