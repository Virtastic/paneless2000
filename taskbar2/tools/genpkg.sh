#!/bin/bash
# genpkg.sh: write 1005 (marco) and 2006 (xfce4-panel) from the private source copies in /var/tmp/paneless-tray/src
P="$(cd "$(dirname "$0")/../.." && pwd)"; B=/var/tmp/paneless-tray/src
hdr() { printf 'Description: %s\nAuthor: Paneless 2000\nForwarded: not-needed\n\n' "$1"; }
{ hdr "Windows 2000 system menu for taskbar buttons: opens above the pointer, right states for minimized windows, 3 px frame made once"; git -C $B/marco/marco-1.26.2 diff -- src; } > $P/taskbar2/marco/1005_paneless-taskbar-system-menu.patch
{ hdr "Windows 2000: a right click on a taskbar button opens the window's system menu"; git -C $B/xfce4-panel-4.20.7 diff -- plugins/tasklist; } > $P/taskbar2/xfce4-panel/2006_paneless-taskbutton-system-menu.patch
wc -l $P/taskbar2/*/*.patch
