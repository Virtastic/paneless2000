d=/tmp/acme; rm -rf $d; mkdir -p $d/DEBIAN $d/usr/lib/systemd/system; cd $d
printf 'Package: acme-backup\nVersion: 1.0\nArchitecture: all\nMaintainer: t <t@localhost>\nDescription: test\n' > DEBIAN/control
printf '#!/bin/sh\nsystemctl daemon-reload; systemctl enable --now acme-agent\n' > DEBIAN/postinst; chmod 755 DEBIAN/postinst
printf '[Unit]\nDescription=Acme Backup Agent\n[Service]\nExecStart=/usr/bin/sleep infinity\n[Install]\nWantedBy=multi-user.target\n' > usr/lib/systemd/system/acme-agent.service
printf '[Unit]\nDescription=Acme Backup Cleanup\n[Service]\nType=oneshot\nExecStart=/bin/true\n' > usr/lib/systemd/system/acme-clean.service
dpkg-deb -b $d /tmp/acme.deb >/dev/null && dpkg -i /tmp/acme.deb 2>&1 | tail -2
mkdir -p /run/systemd/system/dmesg.service.d; printf '[Service]\nExecStartPre=/bin/false\n' > /run/systemd/system/dmesg.service.d/t.conf; systemctl daemon-reload; systemctl start dmesg; systemctl is-failed dmesg
