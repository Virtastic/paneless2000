#!/bin/bash
# lock.sh (root, test machine, user test is logged on, after devs.sh): finding 4 with the real lock (paneless-lock) and with another console in front (chvt).
# A shares Notepad, sends camera and microphone to B; then B has only Remote Desktop Sharing (lock.sh runs rds.sh) and A controls it
cd /opt/nmt; bad=0; ok() { [ "$2" = "$3" ] && echo "PASS $1" || { echo "FAIL $1: $2, wanted $3"; bad=$((bad+1)); }; }
a() { bash c.sh A "$1"; }; b() { bash c.sh B "$1"; }; V=$(fgconsole)
away() { [ "$1" = lock ] && bash x.sh "paneless-lock" || chvt 6; for i in $(seq 60); do s=$(loginctl show-user test -p Display --value); [ "$(loginctl show-session $s -p Active --value)" = no ] && break; sleep .1; done; sleep 1.5; }
back() { if [ "$1" = lock ]; then loginctl unlock-session $s; sleep 1; loginctl activate $s; else chvt $V; fi; sleep 3; }
st="(a.tools['share'].sharer.sharing(), a.media.sending, bool(a.media.cam), a.media.mute_mic, a.phone.in_call())"
for how in lock console; do
  bash share1.sh >/dev/null 2>&1; a "a.send_video(True)" >/dev/null; sleep 2; ok "4 $how: before it, sharing, camera and microphone are on" "$(a "$st")" "(True, True, True, False, True)"
  ok "4 $how: the camera is open" "$(fuser /dev/video10 2>/dev/null | wc -w)" 2; away $how
  ok "4 $how: sharing, picture and microphone end, the call stays" "$(a "$st")" "(False, False, False, True, True)"; ok "4 $how: camera closed" "$(fuser /dev/video10 2>/dev/null | wc -w)" 1
  ok "4 $how: the helper is gone" "$(pgrep -fc 'nm/xcap.p[y]')" 0; ok "4 $how: nothing to see at the other side" "$(b "len(a.tools['share'].views)")" 0; back $how
  ok "4 $how: nothing of it comes back by itself" "$(a "$st")" "(False, False, False, True, True)"
done
login() { a "a.place('10.9.0.2', True)" >/dev/null; sleep 3; }
for how in lock console; do
  bash rds.sh $([ $how = lock ] && echo lock) >/dev/null 2>&1; bash c.sh A "exec('from w2k.nm import dialogs\ndialogs.rds_logon = lambda *x: \"goose-42-test\"\ndialogs.ask = M.ask = lambda *x, **k: True')" >/dev/null; login
  ok "4 Remote Desktop Sharing, $how: connected, and in control" "$(b "(bool(a.sharer), a.phone.in_call(), bool(a.sharer and a.sharer.who))")" "(True, True, True)"; away $how
  ok "4 Remote Desktop Sharing, $how: the connection has ended" "$(b "(bool(a.sharer), a.phone.in_call(), a.sign is None)")" "(False, False, True)"; ok "4 ... at the caller, too" "$(a "a.phone.in_call()")" False; login
  ok "4 ... and nobody comes in while it lasts" "$(b "(bool(a.sharer), a.phone.in_call())")" "(False, False)"; a "[x.response(-5) for x in G.Window.list_toplevels() if isinstance(x, G.Dialog) and x.get_visible()]" >/dev/null; back $how
done
echo "failed: $bad"
