#!/bin/bash
# runs inside the sandbox: WM, mock mail server, Thunderbird with Marionette, a socket relay for the driver, a command fifo
SC=$1
gsettings set org.mate.interface window-scaling-factor "$SC" 2>/dev/null
gsettings set org.mate.Marco.general theme "Redmond97 Millennium" 2>/dev/null
gsettings set org.mate.Marco.general titlebar-font "Tahoma Bold 8" 2>/dev/null
gsettings set org.mate.Marco.general button-layout "menu:minimize,maximize,close" 2>/dev/null
marco --no-composite >/media/marco.log 2>&1 &
python3 -I /mnt/mockmail.py /media/certs $MOCKARGS >/media/mock.log 2>&1 &
python3 -I /mnt/relay.py /media/sock 2828 &
sleep 0.5
# TBARGS="-P <name>": a profile of the profile list instead of a folder of its own (needed to test identities)
PROF="--profile /home/User/profile"; case "$TBARGS" in "-P "*) PROF=; mkdir -p ~/.thunderbird/main; cp /mnt/test-user.js ~/.thunderbird/main/user.js
  [ -f ~/.thunderbird/profiles.ini ] || printf '[Profile0]\nName=default-esr\nIsRelative=1\nPath=main\nDefault=1\n\n[General]\nStartWithLastProfile=1\nVersion=2\n' >~/.thunderbird/profiles.ini;; esac
tb() { /opt/thunderbird/thunderbird --marionette --remote-allow-system-access --no-remote $PROF $TBARGS >>/media/tb.log 2>&1; echo "exit $?" >>/media/tb.log; }
mkdir -p /home/User/profile
[ -f /home/User/profile/user.js ] || cp /mnt/test-user.js /home/User/profile/user.js
: >/media/tb.log; tb &
( for i in $(seq 240); do python3 -I - <<'P' && break
import socket,sys
s=socket.socket(); s.settimeout(1)
sys.exit(s.connect_ex(("127.0.0.1",2828)))
P
sleep 0.25; done; touch /media/ready ) &
while true; do if read -r line </media/fifo; then bash -c "$line" >>/media/cmd.log 2>&1 & fi; done
