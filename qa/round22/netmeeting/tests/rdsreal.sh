#!/bin/bash
# rdsreal.sh (root, test machine, after one.sh): NetMeeting is closed, Remote Desktop Sharing goes on in the real session (password "goose-42-test", of this test only)
cat > /tmp/rdsset.py <<'X'
import sys; sys.path.insert(0, "/usr/lib/paneless-accessories")
from w2k.nm import store
store.save_rds(dict(store.make_verifier("goose-42-test"), on=True, lock=True))
X
bash x.sh "python3 /tmp/rdsset.py"; bash c.sh A "a.rds_changed()"; sleep 2; bash c.sh A "a.win.close_window() if hasattr(a.win,'close_window') else a.win.close()"; sleep 6; ss -lntup | grep mnms
