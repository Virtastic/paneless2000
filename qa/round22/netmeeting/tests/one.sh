#!/bin/bash
# one.sh (root, test machine): the settings of A in the real session of the user (its own message bus), RDS=1 with Remote Desktop Sharing set up
bash two.sh stop; pkill -x mnmsrvc; pkill -f "bin/mnmsrv[c]"; sleep 1; C=/home/test/.config/paneless/netmeeting; mkdir -p $C
[ -n "$KEEP" ] || { rm -f $C/rds.json; echo '{"first":"Person","last":"'${WHO:-A}'","email":"'${WHO:-A}'@example.net","ready":true,"tuned":true,"speed":3,"camera":"Test Camera"}' > $C/settings.json; }; chown -R test:test /home/test/.config/paneless
bash x.sh "setsid python3 /opt/nmt/drive.py A >/tmp/A.log 2>&1 &"
