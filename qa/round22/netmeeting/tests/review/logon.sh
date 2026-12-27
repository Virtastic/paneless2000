#!/bin/bash
# logon.sh (root, test machine, user test is logged on, after devs.sh): one logon to Remote Desktop Sharing with the real box: a wrong password, then the right one (of this test only)
cd /opt/nmt; bad=0; ok() { [ "$2" = "$3" ] && echo "PASS $1" || { echo "FAIL $1: $2, wanted $3"; bad=$((bad+1)); }; }
a() { bash c.sh A "$1"; }; b() { bash c.sh B "$1"; }
box="([x for x in G.Window.list_toplevels() if isinstance(x, G.Dialog) and x.get_visible() and hasattr(x, 'page') and 1000 in x.page.w] or [None])[0]"
msg="next((m.get_property('text') for m in G.Window.list_toplevels() if isinstance(m, G.MessageDialog) and m.get_visible()), None)"
waitbox() { for i in $(seq 40); do [ "$(a "bool($box)")" = True ] && return; sleep .5; done; }
bash rds.sh >/dev/null 2>&1; a "a.place('10.9.0.2', True)" >/dev/null; waitbox
ok "the box is there, OK is grey" "$(a "(lambda d: (d.page.w[1000].get_visibility(), d.page.w[1].get_sensitive()))($box)")" "(False, False)"
[ -n "$PIC" ] && { echo "picture now"; sleep "$PIC"; }
a "(lambda d: (d.page.w[1000].set_text('wrong'), d.page.w[1].clicked()))($box)" >/dev/null; sleep 3; waitbox
ok "a wrong password: asked again, not connected" "$(a "(bool($box), a.phone.in_call())")" "(True, False)"; sleep .3
ok "... and the box says so" "$(a "$msg")" "'The password is not correct. Please try again.'"
ok "... and the other computer shows nothing" "$(b "(bool(a.sharer), a.phone.in_call())")" "(False, False)"
[ -n "$PIC" ] && { echo "picture now"; sleep "$PIC"; }
a "[m.response(-5) for m in G.Window.list_toplevels() if isinstance(m, G.MessageDialog) and m.get_visible()]" >/dev/null; sleep 1
a "(lambda d: (d.page.w[1000].set_text('goose-42-test'), d.page.w[1].clicked()))($box)" >/dev/null; sleep 5
ok "the right one: connected, and in control" "$(b "(bool(a.sharer), a.phone.in_call(), bool(a.sharer and a.sharer.who))")" "(True, True, True)"; ok "the desktop is on the screen here" "$(a "[(v.desktop, v.mine()) for v in a.tools['share'].views.values()]")" "[(True, True)]"
[ -n "$PIC" ] && { echo "picture now"; sleep "$PIC"; }
a "a.phone.hangup()" >/dev/null; sleep 2; ok "Hang Up ends it at both" "$(a "a.phone.in_call()") $(b "(bool(a.sharer), a.phone.in_call())")" "False (False, False)"; echo "failed: $bad"
