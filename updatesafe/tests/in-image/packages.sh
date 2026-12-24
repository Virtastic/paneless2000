#!/bin/bash
# build "next version" packages from real ones: same package, bumped version, one changed file
set -e
cd /tmp; mkdir -p dl && cd dl

rm -f /etc/apt/sources.list.d/cdrom.sources; apt-get update >/dev/null 2>&1 || true
rm -f *.deb; apt-get download xubuntu-default-settings alsa-ucm-conf xfce4-taskmanager libmousepad0 2>&1 | tail -3
repack() { # deb suffix 'shell snippet run in the tree'
  rm -rf t; dpkg-deb -R "$1" t; v=$(sed -n 's/^Version: //p' t/DEBIAN/control)
  sed -i "s/^Version: .*/Version: $v$2/" t/DEBIAN/control
  (cd t; eval "$3"; find . -path ./DEBIAN -prune -o -type f -printf '%P\n' | grep -vxF "$(sed 's#^/##' DEBIAN/conffiles 2>/dev/null)" | xargs -d '\n' md5sum > DEBIAN/md5sums)
  dpkg-deb --root-owner-group -b t "/mnt/pk/$4" >/dev/null; echo "built $4 $v$2"
}
repack xubuntu-default-settings_*.deb .1 'sed -i "s/Greybird/GreybirdNEW/" etc/xdg/xdg-xubuntu/xfce4/xfconf/xfce-perchannel-xml/xsettings.xml; echo "<!-- new -->" >> etc/xdg/xdg-xubuntu/xfce4/xfconf/xfce-perchannel-xml/xfce4-session.xml' xds.deb
repack xfce4-taskmanager_*.deb .1 'echo "X-New=1" >> usr/share/applications/xfce4-taskmanager.desktop' tm.deb
repack libmousepad0_*.deb .1 'true' mousepad.deb
# worst case for the speakers: an update that ships ChromeOS gains for EVE and a generic fallback
H=/usr/share/pixelbook-kit/ucm/overrides/avs_max98927
repack alsa-ucm-conf_*.deb .1 "sed -i \"s/Speaker Volume' 3/Speaker Volume' 5/; s/Current Limit' 7/Current Limit' 3.00A/\" usr/share/alsa/ucm2/Intel/avs/avs_max98927/Google-Eve-1.0.conf; cp $H/*.conf usr/share/alsa/ucm2/conf.d/avs_max98927/" ucm-hot.deb
