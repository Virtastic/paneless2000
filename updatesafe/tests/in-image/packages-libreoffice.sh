#!/bin/bash
# "next versions" of LibreOffice (whole suite: its packages need equal versions), the panel and two plugins, in two small repos
set -e
rm -rf /tmp/w; mkdir -p /tmp/w && cd /tmp/w; apt-get update >/dev/null 2>&1 || true; rm -f /mnt/lo/*.deb
C=usr/lib/libreoffice/share/config/soffice.cfg/modules
sums() { (cd t; find . -path ./DEBIAN -prune -o -type f -printf '%P\n' | grep -vxF "$(sed 's#^/##' DEBIAN/conffiles 2>/dev/null)" | xargs -d '\n' md5sum > DEBIAN/md5sums); }
O=$(apt-cache policy libreoffice-common | sed -n 's/^  Candidate: 4://p'); N=$O.1
apt-get download $(dpkg-query -W -f '${Package}\n' | grep -E '^(libreoffice|python3-uno|ure$|uno-libs|libuno|fonts-opensymbol|liblibreoffice)') >/dev/null 2>&1 || true
for f in *"$O"_*.deb; do p=$(dpkg-deb -f $f Package); rm -rf t; dpkg-deb -R $f t; sed -i "s/$O/$N/g" t/DEBIAN/control
  case $p in
  libreoffice-common) echo NewKey=1 >> t/etc/libreoffice/sofficerc;;
  libreoffice-uiconfig-calc) sed -i 's#http://openoffice.org/2001/menu#http://example.org/2030/menu#' t/$C/scalc/menubar/menubar.xml; echo '<!-- new -->' >> t/$C/scalc/toolbar/standardbar.xml;;
  libreoffice-uiconfig-writer) sed -i 's#http://openoffice.org/2001/statusbar#http://example.org/2030/statusbar#' t/$C/swriter/statusbar/statusbar.xml;;
  esac; sums; dpkg-deb --root-owner-group -Zgzip -z1 -b t /mnt/lo/$p.deb >/dev/null; done; echo "LibreOffice $N: $(ls /mnt/lo | wc -l) packages"
repack() { rm -rf t; dpkg-deb -R "$1" t; sed -i "s/^Version: .*/Version: $2/" t/DEBIAN/control; (cd t; eval "$3"); sums; dpkg-deb --root-owner-group -b t "$4" >/dev/null; }
apt-get download xfce4-panel=4.20.7-1 libxfce4panel-2.0-4=4.20.7-1 xfce4-whiskermenu-plugin xfce4-verve-plugin >/dev/null 2>&1
mkdir -p upd sec sec2
for p in xfce4-panel libxfce4panel-2.0-4; do repack ${p}_*.deb 4.20.7-1ubuntu0.1 true sec2/$p.deb; repack ${p}_*.deb 4.20.8-1 true upd/$p.deb; done
repack xfce4-whiskermenu-plugin_*.deb 99.1 true sec/whisker.deb
repack xfce4-verve-plugin_*.deb 99.1 'sed -i "s/libxfce4panel-2.0-4 (>= [0-9.]*)/libxfce4panel-2.0-4 (>= 4.20.8)/" DEBIAN/control' upd/verve.deb
cp /mnt/lo/*.deb /mnt/pk/tm.deb sec/; cp sec/* sec2/
suite() { # repo suite folder
  mkdir -p $1/pool-$2 $1/dists/$2/main/binary-amd64; cp $3/*.deb $1/pool-$2/; cd $1; dpkg-scanpackages -m pool-$2 /dev/null > dists/$2/main/binary-amd64/Packages 2>/dev/null
  cd dists/$2; f=main/binary-amd64/Packages; printf 'Origin: Ubuntu\nLabel: Ubuntu\nSuite: %s\nCodename: resolute\nVersion: 26.04\nArchitectures: amd64\nComponents: main\nDate: %s\nSHA256:\n %s %s %s\n' \
    $2 "$(date -Ru)" $(sha256sum $f | cut -d' ' -f1) $(stat -c %s $f) $f > Release; cd /tmp/w; }
rm -rf /mnt/repo2 /mnt/repo3
suite /mnt/repo2 resolute-updates upd; suite /mnt/repo2 resolute-security sec; suite /mnt/repo3 resolute-updates upd; suite /mnt/repo3 resolute-security sec2
