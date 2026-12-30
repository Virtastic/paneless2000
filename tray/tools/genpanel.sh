#!/bin/bash
# genpanel.sh: write tray/xfce4-panel/2003,2004 from the private source copy (git diff against hidpi2's 2001+2002)
. "$(dirname "${BASH_SOURCE[0]}")/env.sh"; cd $B/src/xfce4-panel-4.20.7; git add -N common/paneless-taskbar-menu.h
hdr() { printf 'Description: %s\nAuthor: PANELESS\nForwarded: not-needed\n\n' "$1"; }
{ hdr "Windows 2000 notification area: 16 px icons in 18 px cells, new icons at the right end"; git diff -- plugins/systray; } > $P/tray/xfce4-panel/2003_paneless-systray-cells.patch
{ hdr "Windows 2000 taskbar menu; the clock reacts to a double click only"; git diff -- common libxfce4panel panel plugins/clock; } > $P/tray/xfce4-panel/2004_paneless-taskbar-menu.patch
{ hdr "Windows 2000 tooltips for Quick Launch, Show Desktop and the Start button: one plain line"; git diff -- plugins/launcher plugins/showdesktop; } > $P/tray/xfce4-panel/2005_paneless-quicklaunch-tooltips.patch
wc -l $P/tray/xfce4-panel/*.patch
