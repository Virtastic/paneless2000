#!/bin/bash
# odd cases on an installed release 1 that has update file 3 at hand. Prints what Setup says; the machine must stay as it is.
curl -fsS http://10.0.2.2:8157/drive.py > /root/drive.py; curl -fsS http://10.0.2.2:8157/inst.sh > /root/inst.sh
say() { echo; echo "##### $*"; }
state() { dpkg-query -W -f '${Package} ${Version} ${db:Status-Abbrev}\n' windows-2000-update marco 2>/dev/null | tr '\n' ';'; ls /var/lib/paneless/update 2>/dev/null | tr '\n' ' '; echo; }
say "damaged file"; bash /root/inst.sh >/dev/null; systemctl stop paneless-update; P=/usr/share/paneless/update/payload.tar.xz; printf 'XXXX' | dd of=$P bs=1 seek=2000000 conv=notrunc 2>/dev/null; systemctl start paneless-update; timeout 60 python3 -I /root/drive.py "start archive"; sleep 1; python3 -I /root/drive.py bye & sleep 4; kill %1 2>/dev/null; state
say "battery 20 %, not plugged in"; bash /root/inst.sh >/dev/null; modprobe test_power && { echo off > /sys/module/test_power/parameters/ac_online; echo 20 > /sys/module/test_power/parameters/battery_capacity; echo discharging > /sys/module/test_power/parameters/battery_status; echo off > /sys/module/test_power/parameters/usb_online; }; grep . /sys/class/power_supply/*/{type,online,capacity,status} 2>/dev/null; timeout 60 python3 -I /root/drive.py "start archive"; state
say "same, plugged in, then no space"; echo on > /sys/module/test_power/parameters/ac_online; echo charging > /sys/module/test_power/parameters/battery_status; fallocate -l $(( $(df --output=avail -B1 / | tail -1) - 150000000 )) /big; systemctl restart paneless-update; timeout 60 python3 -I /root/drive.py "start archive"; rm /big; systemctl restart paneless-update; state
say "the window is gone (log off): the engine leaves by itself after two minutes"; timeout 20 python3 -I /root/drive.py info; sleep 128; state; bash /root/inst.sh >/dev/null
say "cancel while archiving"; python3 -I - <<'P'
import socket,json
s=socket.socket(socket.AF_UNIX); s.connect('/run/paneless-update/sock'); f=s.makefile('r'); s.sendall(b'start archive\n'); sent=0
for l in f:
    m=json.loads(l)
    if m['type']=='progress' and m['title'].startswith('Backing') and not sent: s.sendall(b'cancel\n'); sent=1
    if m['type'] in ('cancelled','done','error','nocancel'): print(m); break
P
sleep 4; state
say "somebody else on this computer talks to the engine"; bash /root/inst.sh >/dev/null; sleep 1; su anna -c 'python3 -c "
import socket; s=socket.socket(socket.AF_UNIX); s.connect(\"/run/paneless-update/sock\")"' 2>&1 | tail -1; su test -c '/usr/lib/paneless/update/engine undo; /usr/lib/paneless/update/engine launch' 2>&1 | grep -c "engine launch"
say "apt is busy"; (exec 9>/var/lib/dpkg/lock-frontend; python3 -c "
import fcntl,time; f=open('/var/lib/dpkg/lock-frontend','w'); fcntl.lockf(f,fcntl.LOCK_EX); time.sleep(12)") & sleep 1; time timeout 60 python3 -I /root/drive.py info
modprobe -r test_power; systemctl stop paneless-update; env W2K_ENGINE=1 dpkg --purge windows-2000-update >/dev/null 2>&1; state
