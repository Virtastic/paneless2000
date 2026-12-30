#!/bin/bash
# dialer.sh (root, test machine): an Internet call of Phone Dialer reaches the other computer. B runs in its own network; NetMeeting itself is started by Phone Dialer
cd /opt/nmt; bash two.sh; sleep 6; pkill -f "drive.py [A]"; C=/home/test/.config/paneless/netmeeting; mkdir -p $C; echo '{"first":"Person","last":"A","email":"A@example.net","ready":true,"tuned":true,"speed":3}' > $C/settings.json; chown -R test:test /home/test/.config/paneless; sleep 1
cat > /tmp/dial.py <<'X'
import sys, types; sys.path[:0] = ["/usr/lib/paneless/cpl2", "/usr/share/paneless/cpl"]
import phonedial as D
D.write_log = lambda *a: None; C = next(c for c in vars(D).values() if isinstance(c, type) and "place" in vars(c) and "modem" in vars(c))
C.place(types.SimpleNamespace(set=types.SimpleNamespace(called=lambda e: None), states=lambda: None, win=None), {"type": "internet", "name": "B", "address": "10.9.0.2"})
X
bash x.sh "python3 /tmp/dial.py" 2>/dev/null; sleep 6; ps -u test -o args | grep "[c]onf callto"
