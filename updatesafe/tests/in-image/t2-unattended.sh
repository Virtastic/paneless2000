#!/bin/bash
# after a full upgrade: unattended-upgrades, then apt, with a new sofficerc, a new menu format, a plugin update and a panel update
export DEBIAN_FRONTEND=noninteractive
M=/usr/lib/libreoffice/share/config/soffice.cfg/modules
rm -f /etc/apt/sources.list.d/{cdrom,ubuntu,mozilla}.sources /etc/apt/sources.list.d/t.list
printf 'deb [trusted=yes] file:/mnt/repo2 resolute-security main\ndeb [trusted=yes] file:/mnt/repo2 resolute-updates main\n' > /etc/apt/sources.list.d/t.list
apt-get update 2>&1 | grep -E '^(E|W)'
v() { dpkg-query -W -f '${Package} ${Version}\n' libreoffice-common libreoffice-uiconfig-calc xfce4-whiskermenu-plugin xfce4-verve-plugin xfce4-panel libxfce4panel-2.0-4 xfce4-taskmanager; }
echo "-- unattended-upgrade"; unattended-upgrade --debug >/tmp/uu.log 2>&1; echo "rc=$?"
grep -E "has conffile prompt|blacklist due|Packages that will be upgraded" /tmp/uu.log | cut -c1-250; v
echo "-- apt full-upgrade (plugin that needs a newer panel library is pending)"; apt-get -y full-upgrade </dev/null 2>&1 | grep -vE "^(Reading|Building|Preparing|Unpacking|Setting|Processing|Get|\(Reading|Fetched)" | head -20; v | grep -E "panel|verve"
dpkg --audit
echo "-- files"; ls -la /etc/libreoffice/ | awk '{print $1,$5,$9,$10,$11}' | grep soffice; grep -c '^Logo=0' /etc/libreoffice/sofficerc
for f in menubar/menubar.xml toolbar/standardbar.xml; do ls -l $M/scalc/$f* | awk '{print $5,$9,$10,$11}' | sed "s#$M/##g"; done
cat /var/log/paneless-reapply.log 2>/dev/null; command -v paneless-reapply >/dev/null && paneless-reapply --check
