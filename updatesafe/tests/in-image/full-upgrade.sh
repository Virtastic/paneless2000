#!/bin/bash
# real full-upgrade against the Ubuntu archive of the day
export DEBIAN_FRONTEND=noninteractive
[ -e /usr/sbin/policy-rc.d ] || { printf '#!/bin/sh\nexit 101\n' >/usr/sbin/policy-rc.d; chmod +x /usr/sbin/policy-rc.d; }
apt-get update >/dev/null 2>&1; cp -n /mnt/debs/*.deb /var/cache/apt/archives/ 2>/dev/null
apt-get -y full-upgrade </dev/null > /mnt/log/full-upgrade.log 2>&1; echo "apt rc=$?"; dpkg --audit | head; grep -E "^Selected|^[0-9]+ upgraded|kept back|^Upgrading|Not upgrading|validate seed" /mnt/log/full-upgrade.log | head
cp -n /var/cache/apt/archives/*.deb /mnt/debs/ 2>/dev/null
cat /var/log/paneless-reapply.log 2>/dev/null; paneless-reapply --check 2>/dev/null | grep -v '^note'
ls -la /usr/lib/libreoffice/share/registry/ | grep paneless; rm -f /var/cache/apt/archives/*.deb
