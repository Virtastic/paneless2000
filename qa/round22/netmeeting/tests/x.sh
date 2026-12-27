#!/bin/bash
# x.sh COMMAND (root, test machine): run something in the session of the user test
U=$(id -u test); cd /home/test; exec sudo -u test DISPLAY=:0 XDG_RUNTIME_DIR=/run/user/$U DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$U/bus XDG_CURRENT_DESKTOP=XFCE bash -c "$(tr '\0' '\n' < /proc/$(pgrep -u test -x xfce4-session | head -1)/environ | grep -E '^(GTK|GDK|QT|XDG_CONFIG_DIRS|LD_PRELOAD|LANG|MENT)' | sed 's/^\([^=]*\)=\(.*\)$/export \1='"'\2'"'/'); $1"
