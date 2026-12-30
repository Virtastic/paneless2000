#!/bin/bash
# two.sh (root, test machine): two NetMeetings, A in the user's own network and B in another one (10.9.0.1 and 10.9.0.2), with their own settings and session bus
[ "$1" = stop ] && { pkill -f "/opt/nmt/drive.p[y]"; sleep 1; exit; }
ip netns exec nmb ip link show nmb0 >/dev/null 2>&1 || { ip link del nma0; ip netns del nmb; } 2>/dev/null     # what core.py has left
ip netns add nmb 2>/dev/null && { ip link add nma0 type veth peer name nmb0; ip link set nmb0 netns nmb; ip addr add 10.9.0.1/24 dev nma0; ip link set nma0 up
  ip netns exec nmb sh -c 'ip addr add 10.9.0.2/24 dev nmb0; ip link set nmb0 up; ip link set lo up'; }
for x in A B; do
  d=/home/test/nmt$x; mkdir -p $d/paneless/netmeeting; ln -sfn /home/test/.config/xfce4 $d/xfce4; ln -sfn /home/test/.config/gtk-3.0 $d/gtk-3.0
  [ -f $d/paneless/netmeeting/settings.json -a -n "$KEEP" ] || echo '{"first":"Person","last":"'$x'","email":"'$x'@example.net","ready":true,"tuned":true,"speed":3,"folder":"/home/test/got'$x'","camera":"'$([ $x = A ] && echo Test || echo Second)' Camera"}' > $d/paneless/netmeeting/settings.json
  chown -R -h test:test $d
done
bash /opt/nmt/x.sh "XDG_CONFIG_HOME=/home/test/nmtA setsid dbus-run-session python3 /opt/nmt/drive.py A >/tmp/A.log 2>&1 &"
ip netns exec nmb bash /opt/nmt/x.sh "XDG_CONFIG_HOME=/home/test/nmtB setsid dbus-run-session python3 /opt/nmt/drive.py B >/tmp/B.log 2>&1 &"
