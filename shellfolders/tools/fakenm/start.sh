#!/bin/bash
# inside the sandbox only: a private bus in place of the system bus, with the fake NetworkManager on it. Prints the variable to export.
[ -d /tmp/k/fakenm ] && [ -d /tmp/t/c ] || exit 1
cat > /tmp/rt/sysbus.conf <<X
<!DOCTYPE busconfig PUBLIC "-//freedesktop//DTD D-Bus Bus Configuration 1.0//EN" "http://www.freedesktop.org/standards/dbus/1.0/busconfig.dtd">
<busconfig><listen>unix:path=/tmp/rt/sysbus</listen><policy context="default"><allow send_destination="*"/><allow own="*"/><allow receive_sender="*"/></policy></busconfig>
X
[ -S /tmp/rt/sysbus ] || setsid dbus-daemon --config-file=/tmp/rt/sysbus.conf --nofork --nopidfile > /tmp/t/sysbus.log 2>&1 < /dev/null &
sleep 0.7; export DBUS_SYSTEM_BUS_ADDRESS=unix:path=/tmp/rt/sysbus
setsid python3 /tmp/k/fakenm/fakenm.py > /tmp/t/fakenm.log 2>&1 < /dev/null &
sleep 1.2; cat /tmp/t/fakenm.log; tail -1 /tmp/t/nm.log
