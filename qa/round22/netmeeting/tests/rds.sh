#!/bin/bash
# rds.sh (root, test machine): B is only Remote Desktop Sharing (password "goose-42-test", of this test only), A a NetMeeting that calls it
bash two.sh stop; KEEP=1 bash two.sh; sleep 5; pkill -f "drive.py [B]"; sleep 1
cat > /tmp/rdsset.py <<'X'
import sys; sys.path.insert(0, "/usr/lib/paneless-accessories")
from w2k.nm import store
v = store.make_verifier("goose-42-test"); store.save_rds(dict(v, on=True, lock=len(sys.argv) > 1)); print(store.rds())
X
bash x.sh "XDG_CONFIG_HOME=/home/test/nmtB python3 /tmp/rdsset.py $1"
ip netns exec nmb bash /opt/nmt/x.sh "NMT=rds XDG_CONFIG_HOME=/home/test/nmtB setsid dbus-run-session python3 /opt/nmt/drive.py B >/tmp/B.log 2>&1 &"
sleep 4; ip netns exec nmb ss -Hltunp | awk '{print $1,$5}'; cat /tmp/B.log
