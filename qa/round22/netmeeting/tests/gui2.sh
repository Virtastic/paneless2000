#!/bin/bash
# gui2.sh (root, test machine): SpeedDials, callto:, running in the background, sizes of the picture, what is kept after a restart
C=/home/test/.config/paneless/netmeeting; bash one.sh; sleep 6; w() { bash c.sh A "$1"; }
titles='[(x.get_title(), x.page.w[1402].get_child().get_text() if hasattr(x,"page") and 1402 in x.page.w else "") for x in G.Window.list_toplevels() if x.get_visible() and x.get_title()]'
echo "== SpeedDial"; bash x.sh "python3 -c \"
import sys; sys.path.insert(0,'/usr/lib/paneless-accessories')
from w2k.nm import store
print(store.add_speed_dial('../../Eve \\\\u202e', '10.9.0.9')); print(store.speed_dials())\""; f=$(ls $C/SpeedDial/*.cnf | head -1); cat "$f"
bash x.sh "setsid xdg-open '$f' >/dev/null 2>&1 &"; sleep 4; w "$titles"; w "a.phone.dialing"; w "[x.response(-6) for x in G.Window.list_toplevels() if x.get_title() == 'Place A Call']"
echo "== callto:"; bash x.sh "setsid xdg-open 'callto:10.9.0.7' >/dev/null 2>&1 &"; sleep 4; w "$titles"; w "a.phone.dialing"; w "[x.response(-6) for x in G.Window.list_toplevels() if x.get_title() == 'Place A Call']"
bash x.sh "timeout 5 conf 'callto:\$(touch /tmp/OWNED)+type=x'"; sleep 2; w "$titles"; ls /tmp/OWNED; w "[x.response(-6) for x in G.Window.list_toplevels() if x.get_title() == 'Place A Call']"
echo "== picture sizes"; for z in 100% 200% 300% 400%; do w "a.win.mb.items['$z'].set_active(True)" >/dev/null; sleep .7; echo "$z $(w '(a.win.video.get_allocated_width(), a.win.video.get_allocated_height(), a.win.get_size())')"; done; w "a.win.mb.items['100%'].set_active(True)"; sleep .5; w "a.win.get_size()"
echo "== background"; w "(a.set.__setitem__('background', True), a.options_changed(dict(a.set)) if False else a.autostart(), a.tray(), a.win.move(300, 200))"; sleep 1; ls /home/test/.config/autostart; w "a.win.close()"; sleep 1; w "(a.win.get_visible(), a.icon.get_visible())"; ss -lntu | grep -c 506
bash x.sh "conf &"; sleep 2; w "(a.win.get_visible(), a.win.get_position())"; w "(a.set.__setitem__('background', False), a.autostart(), a.tray(), a.win.close())"; sleep 2; pgrep -f "drive.py A" || echo "gone"; ss -lntu | grep 506; ls /home/test/.config/autostart
echo "== after a restart"; KEEP=1 bash one.sh; sleep 6; w "a.win.get_position()"; ls -la $C; cat $C/settings.json; bash log.sh
