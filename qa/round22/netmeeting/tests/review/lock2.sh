#!/bin/bash
# lock2.sh (root, test machine, after devs.sh): finding 4 with the program as it is started by the system (mnmsrvc in the real session), and the camera window. Real lock
cd /opt/nmt; bad=0; ok() { [ "$2" = "$3" ] && echo "PASS $1" || { echo "FAIL $1: $2, wanted $3"; bad=$((bad+1)); }; }; s=$(loginctl show-user test -p Display --value)
active() { loginctl show-session $s -p Active --value; }; lock() { bash x.sh paneless-lock; for i in $(seq 60); do [ "$(active)" = no ] && break; sleep .1; done; sleep 1.5; }; back() { loginctl unlock-session $s; sleep 1; loginctl activate $s; sleep 3; }
bash two.sh >/dev/null 2>&1; sleep 6; bash one.sh >/dev/null 2>&1; ip netns exec nmb bash x.sh "XDG_CONFIG_HOME=/home/test/nmtB setsid dbus-run-session python3 /opt/nmt/drive.py B >/tmp/B.log 2>&1 &"; sleep 5; bash rdsreal.sh
b() { bash c.sh B "$1"; }; b "exec('from w2k.nm import dialogs\ndialogs.rds_logon = lambda *x: \"goose-42-test\"\ndialogs.ask = M.ask = lambda *x, **k: True')" >/dev/null
b "a.place('10.9.0.1', True)"; sleep 4; ok "4 mnmsrvc: B is connected and in control" "$(b "(a.phone.in_call(), [v.mine() for v in a.tools['share'].views.values()] if 'share' in a.tools else 0)")" "(True, [True])"
lock; ok "4 mnmsrvc: locked, the connection has ended" "$(b "a.phone.in_call()")" False; ok "4 mnmsrvc: no helper is left" "$(pgrep -fc 'nm/xcap.p[y]')" 0; back; pkill -x mnmsrvc; pkill -f "bin/mnmsrv[c]"; rm -f /home/test/.config/paneless/netmeeting/rds.json; bash two.sh stop
bash x.sh "setsid paneless-camera >/tmp/cam2.log 2>&1 </dev/null &"; sleep 5; n() { fuser /dev/video10 /dev/video11 2>/dev/null | wc -w; }; ok "4 camera window: the camera is on" "$(n)" 3; lock; ok "4 camera window: locked, the camera is off" "$(n)" 2; back; sleep 2; echo "after coming back: $(n)"
pkill -f "bin/paneless-camer[a]"; sleep 1
bash one.sh >/dev/null 2>&1; sleep 6; (timeout 60 bash c.sh A "a.win.tuning()" >/dev/null 2>&1 &); sleep 2; m() { bash x.sh "pactl list source-outputs" | grep -c 'application.name = "NetMeeting"'; }
nx="[w.next() for w in G.Window.list_toplevels() if hasattr(w, 'back_to')]"; for i in 1 2 3; do bash c.sh A "$nx" >/dev/null; sleep .7; done; ok "+ Audio Tuning Wizard: the microphone page listens" "$(m)" 1; lock; ok "+ locked: it does not" "$(m)" 0; back; ok "+ and goes on afterwards" "$(m)" 1
bash c.sh A "[w.response(-6) for w in G.Window.list_toplevels() if hasattr(w, 'back_to')]" >/dev/null; sleep 1; ok "+ closed: the microphone is free" "$(m)" 0; bash two.sh stop; echo "failed: $bad"
