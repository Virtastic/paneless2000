#!/bin/bash
# menus.sh OUT [K]: shoot Notepad's File menu, a text box' edit menu, the taskbar menu and the system menu (start.sh must run)
. "$(dirname "$0")/env.sh"; P="$(cd "$(dirname "$0")/../.." && pwd)"; H=$P/tray/tools/h; O=$1 K=${2:-1}; mkdir -p $O; X() { $H x xdotool "$@"; }; HH=$((600*K))
X key Escape; [ -z "$KEEP" ] && { $P/tray/tools/in 'for i in $(wmctrl -l | grep -v xfce4-panel | cut -d" " -f1); do wmctrl -i -c $i; done; sleep .5; (paneless-notepad >/dev/null 2>&1 &); sleep 3; wmctrl -r Notepad -e 0,94,100,500,380'; sleep .5; }
esc() { X key Escape; X key Escape; sleep .3; }
X mousemove $((300*K)) $((250*K)) click 1; sleep .3
X key alt+f; sleep .7; $H shot $O/file.png; esc; X key alt+e; sleep .7; $H shot $O/edit.png; esc
X mousemove $((300*K)) $((250*K)) click 3; sleep .7; $H shot $O/ctx.png; esc
X key alt+space; sleep .7; $H shot $O/sys.png; esc
X mousemove $((20*K)) $((HH-13*K)) click 3; sleep .7; $H shot $O/bar.png; esc
X mousemove $((500*K)) $((HH-13*K)) click 3; sleep .7; $H shot $O/bar2.png; esc
X mousemove $((200*K)) $((HH-13*K)) click 3; sleep .7; $H shot $O/task.png; esc
