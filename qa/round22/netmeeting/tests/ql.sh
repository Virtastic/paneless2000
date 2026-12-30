#!/bin/bash
# ql.sh (session of the user): takes our button out of Quick Launch again and lets the program make it anew, twice
q() { xfconf-query -c xfce4-panel "$@"; }
python3 - <<'P'
import subprocess
q=lambda *a: subprocess.run(["xfconf-query","-c","xfce4-panel",*a],capture_output=True,text=True).stdout
ids=[x.strip() for x in q("-p","/panels/panel-1/plugin-ids").splitlines() if x.strip().isdigit()]
bad=[i for i in ids if "ql-conf" in q("-p","/plugins/plugin-%s/items"%i) or not q("-p","/plugins/plugin-"+i).strip()]
for i in bad: q("-p","/plugins/plugin-"+i,"-r","-R"); subprocess.run("rm -rf ~/.config/xfce4/panel/launcher-"+i,shell=True)
q("-p","/panels/panel-1/plugin-ids","-n","-a",*sum((["-t","int","-s",i] for i in ids if i not in bad),[]))
P
[ -n "$1" ] || (sys=/usr/lib/paneless-accessories; for i in 1 2; do python3 -c "import sys; sys.path.insert(0,'$sys'); from w2k.nm import wizard; wizard.quick_launch()"; done)
q -p /panels/panel-1/plugin-ids | tail -n +3 | tr '\n' ' '; q -lv | grep ql
