#!/bin/bash
# inside the sandbox: marco, mock mail server, the program with Marionette, a relay socket for the driver, a command fifo
SC=$1
gsettings set org.mate.interface window-scaling-factor "$SC" 2>/dev/null
gsettings set org.mate.Marco.general theme "Redmond97 Millennium" 2>/dev/null
gsettings set org.mate.Marco.general titlebar-font "Tahoma Bold 8" 2>/dev/null
gsettings set org.mate.Marco.general button-layout "menu:appmenu,minimize,maximize,close" 2>/dev/null
marco --no-composite >/media/marco.log 2>&1 &
python3 -I /mnt/mockmail.py /media/certs $MOCKARGS >/media/mock.log 2>&1 &
[ -f /mnt/web.py ] && python3 -I /mnt/web.py /media/certs >/media/web.log 2>&1 &
python3 -I /mnt/relay.py /media/sock 2828 &
sleep 0.5
mkdir -p /home/User/profile
if [ "$APP" = ff ]; then BIN=/usr/lib/firefox/firefox; else BIN=/opt/thunderbird/thunderbird; [ -f /home/User/profile/user.js ] || cp /mnt/test-user.js /home/User/profile/user.js; fi
[ -f /media/user.js ] && cp /media/user.js /home/User/profile/user.js
app() { $BIN --marionette --remote-allow-system-access --no-remote --profile /home/User/profile $APPARGS >>/media/app.log 2>&1; echo "exit $?" >>/media/app.log; }
export -f app; export BIN
: >/media/app.log; app &
( for i in $(seq 240); do python3 -I - <<'P' && break
import socket,sys
s=socket.socket(); s.settimeout(1)
sys.exit(s.connect_ex(("127.0.0.1",2828)))
P
sleep 0.25; done; touch /media/ready ) &
while true; do if read -r line </media/fifo; then bash -c "$line" >>/media/cmd.log 2>&1 & fi; done
