#!/bin/bash
# in the VM as root: put an update file in as pkexec's helper does, without a window; then drive.py works the engine
curl -fsS http://10.0.2.2:8157/drive.py > /root/drive.py; curl -fsS "http://10.0.2.2:8157/${1:-Windows2000-Update-3.deb}" -o /tmp/u.deb; chmod 644 /tmp/u.deb
env -i PATH=/usr/sbin:/usr/bin:/sbin:/bin PKEXEC_UID=1000 DEBIAN_FRONTEND=noninteractive apt-get -y install --reinstall --allow-downgrades /tmp/u.deb 2>&1 | tail -3
