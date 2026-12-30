#!/bin/bash
# inside the harness: RESULT line with stacking, active window, processes, panel state, caption hints
a=$(xprop -root _NET_ACTIVE_WINDOW | sed 's/.*# //'); o=
cls() { xprop -id "$1" WM_CLASS WM_NAME 2>/dev/null | sed -n 's/^WM_CLASS.*= "\([^"]*\)".*/\1/p' | sed 's/paneless-setup-backdrop/BACKDROP/;s/xfce4-panel/panel/;s/ubuntu_bootstrap/INSTALLER/;s/xfdesktop/desktop/'; }
for i in $(xprop -root _NET_CLIENT_LIST_STACKING | sed 's/.*# //;s/,//g'); do
  n=$(cls $i); case $n in panel) xprop -id $i _NET_WM_STATE | grep -q BELOW && n="$n(below)";; INSTALLER) n="$n[$(xprop -id $i _MOTIF_WM_HINTS | sed 's/.*= //;s/ //g')]";; esac; o="$o < $n"; done
p=; pgrep -f "setup-backdrop.p[y] --watch" >/dev/null && p="$p bg"; pgrep -f "setup-backdrop-ru[n]" >/dev/null && p="$p supervisor"; pgrep -f "standin.p[y]" >/dev/null && p="$p installer"
echo "RESULT ${o# < } | active=$(cls $a) | running:$p"
