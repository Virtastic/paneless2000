#!/bin/bash
# repairs, run inside a throw-away copy of the protected image with a fake Pixelbook DMI
export DEBIAN_FRONTEND=noninteractive
P=0; F=0; ok(){ if eval "$2"; then echo "PASS $1"; P=$((P+1)); else echo "FAIL $1"; F=$((F+1)); fi; }
R=/usr/local/sbin/paneless-reapply; L=/var/log/paneless-reapply.log
X=/etc/xdg/xdg-xubuntu/xfce4/xfconf/xfce-perchannel-xml; TM=/usr/share/applications/xfce4-taskmanager.desktop
U=/usr/share/alsa/ucm2; I=$U/Intel/avs/avs_max98927/Google-Eve-1.0.conf
LIB=/usr/lib/x86_64-linux-gnu/libmousepad.so.0.0.0
aptg(){ apt-get -y --allow-downgrades "$@" </dev/null >/tmp/apt.log 2>&1; }
apt-get update >/dev/null 2>&1

echo "== first boot on EVE"
/usr/local/sbin/pixelbook-setup; ok "pixelbook-setup exit 0" "[ $? = 0 ]"
ok "speaker paths diverted" "[ $(grep -c '^/usr/share/alsa/ucm2.*avs_max98927.*conf$' /var/lib/dpkg/diversions) = 5 ]"
ok "--ucm-check clean" "/usr/local/sbin/pixelbook-setup --ucm-check"
$R --check; ok "--check clean on a fresh install" "[ $? = 0 ]"

echo "== update of alsa-ucm-conf that ships hot gains, through apt"
aptg install /mnt/pk/ucm-hot.deb; ok "apt exit 0" "[ $? = 0 ]"
ok "package is installed" "dpkg-query -W alsa-ucm-conf | grep -q '[.]1$'"
ok "active profile is the reviewed one" "cmp -s $I /usr/share/pixelbook-kit/ucm-eve-safe/Google-Eve-1.0.conf"
ok "hot version parked in .distrib" "grep -q \"Speaker Volume' 5\" $I.distrib"
for n in Google-Eve-1.0 avs_max98927; do ok "conf.d/$n.conf resolves to it" "[ \$(readlink -f $U/conf.d/avs_max98927/$n.conf) = $I ]"; done
ok "generic HiFi.conf not reachable" "[ ! -e $U/conf.d/avs_max98927/HiFi.conf ]"
ok "no ucm-suspect marker" "[ ! -e /var/lib/pixelbook-kit/ucm-suspect ]"
echo "== same by plain dpkg -i (no apt hook runs)"
aptg install --reinstall alsa-ucm-conf=$(apt-cache madison alsa-ucm-conf | awk 'NR==1{print $3}'); dpkg -i /mnt/pk/ucm-hot.deb >/dev/null 2>&1
ok "still the reviewed profile" "cmp -s $I /usr/share/pixelbook-kit/ucm-eve-safe/Google-Eve-1.0.conf && /usr/local/sbin/pixelbook-setup --ucm-check"
echo "== somebody overwrites the profile by hand"
sed -i "s/Speaker Volume' 3/Speaker Volume' 6/" $I; ln -sf HP-Soraka-1.0.conf $U/conf.d/avs_max98927/avs_max98927.conf
$R --check; ok "--check reports it" "[ $? = 1 ]"
$R --boot; ok "boot check repairs it" "/usr/local/sbin/pixelbook-setup --ucm-check"
ok "logged" "grep -q 'speaker profile' $L"

echo "== conffile changed upstream (xubuntu-default-settings), no question"
aptg install /mnt/pk/xds.deb; ok "apt exit 0" "[ $? = 0 ]"
ok "xsettings.xml still PANELESS" "grep -q 'value=\"PANELESS\"' $X/xsettings.xml"
ok "marco still the session WM" "grep -q marco $X/xfce4-session.xml"
ok "new version saved as .dpkg-dist" "[ -e $X/xsettings.xml.dpkg-dist ]"
echo "== conffile taken from the package by the user's own apt options (confnew)"
aptg install --reinstall -o Dpkg::Options::=--force-confnew -o Dpkg::Options::=--force-confask xubuntu-default-settings=26.04
$R --hook; ok "xsettings.xml still PANELESS" "grep -q 'value=\"PANELESS\"' $X/xsettings.xml"

echo "== desktop file (diverted)"
aptg install /mnt/pk/tm.deb; ok "NoDisplay kept" "grep -q NoDisplay $TM && ! grep -q X-New $TM"
ok "Ubuntu's new one in .distrib" "grep -q X-New $TM.distrib"
echo "== program edited in place (recipe)"
ok "patched before" "grep -q ' - Notepad' $LIB"
aptg install /mnt/pk/mousepad.deb; ok "patched after a libmousepad update" "grep -q ' - Notepad' $LIB"
ok "logged" "grep -q 'Notepad titles patched again' $L"
echo "== a package starts shipping one of our paths"
FM=/usr/share/dbus-1/services/org.freedesktop.FileManager1.service
mkdir -p /tmp/n/DEBIAN /tmp/n${FM%/*}; echo "[D-BUS Service]" >/tmp/n$FM; echo "Exec=/usr/bin/nautilus" >>/tmp/n$FM
printf 'Package: fakenautilus\nVersion: 1\nArchitecture: all\nMaintainer: t <t@example.org>\nDescription: t\n' >/tmp/n/DEBIAN/control
(cd /tmp/n; md5sum .$FM | sed 's# \./# #' >DEBIAN/md5sums); dpkg-deb -b /tmp/n /tmp/n.deb >/dev/null
aptg install /tmp/n.deb; ok "FileManager1 is Explorer again" "grep -q paneless $FM"
aptg install --reinstall /tmp/n.deb; ok "and stays (now diverted)" "grep -q paneless $FM && grep -q nautilus $FM.distrib"
echo "== the user's own edits are respected"
echo '# mine' >> /etc/xdg/xfce4/helpers.rc; $R --hook; ok "edited conffile kept" "grep -q '# mine' /etc/xdg/xfce4/helpers.rc"
echo '# mine' >> $TM; $R --hook; ok "edited desktop file kept" "grep -q '# mine' $TM"
$R --check | tail -4
echo "== our own file deleted by the user"
rm -f /etc/apt/sources.list.d/mozilla.sources; $R --hook; ok "stays deleted" "[ ! -e /etc/apt/sources.list.d/mozilla.sources ]"
echo "== package removed"
aptg purge xfce4-taskmanager; ok "our diverted copy goes with it" "[ ! -e $TM ]"
aptg install xfce4-taskmanager; ok "and comes back on reinstall" "grep -q NoDisplay $TM"
echo "== the hook can never break apt"
cp /usr/share/paneless/reapply/manifest.json /tmp/m; echo '{broken' > /usr/share/paneless/reapply/manifest.json
aptg install --reinstall xfce4-taskmanager; ok "corrupt manifest: apt exit 0" "[ $? = 0 ]"; tail -1 $L
rm /usr/share/paneless/reapply/manifest.json; aptg install --reinstall xfce4-taskmanager; ok "missing manifest: apt exit 0" "[ $? = 0 ]"
cp /tmp/m /usr/share/paneless/reapply/manifest.json
printf '#!/bin/sh\n# paneless-watch: /nonexistent\nexit 1\n' >/usr/lib/paneless/reapply.d/99-bad; chmod +x /usr/lib/paneless/reapply.d/99-bad
aptg install --reinstall xfce4-taskmanager; ok "failing recipe: apt exit 0" "[ $? = 0 ]"; tail -1 $L; rm /usr/lib/paneless/reapply.d/99-bad
mv /usr/bin/python3 /usr/bin/python3.off; aptg install --reinstall alsa-ucm-conf; ok "python3 missing: apt exit 0" "[ $? = 0 ]"; mv /usr/bin/python3.off /usr/bin/python3
echo "== speed"; $R; for i in 1 2 3; do /usr/bin/time -f '%es %MKB hook, nothing to do' $R --hook; done
echo "--- log"; cat $L; echo "$P passed, $F failed"
