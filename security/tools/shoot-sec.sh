#!/bin/bash
# Windows Security flow screenshots (run inside xrun.sh, marco running)
export PATH=$SP/fakebin:$PATH      # fake passwd: current password "oldpw"
L=$PANELESS_SECURITY_LIB
python3 $L/security_dialog.py >$E/sec.log 2>&1 &
P=$!; sleep 2.5
import -window root $SEC/screenshots/security-dialog.png
xdotool key alt+c; sleep 1.5                                  # Change Password...
import -window root $SEC/screenshots/changepw.png
xdotool type oldpw; xdotool key Tab; xdotool type newpassword1; xdotool key Tab; xdotool type newpassword2; xdotool key Return; sleep 1
import -window root $SEC/screenshots/changepw-mismatch.png
xdotool key Return; sleep 0.5
xdotool type newpassword1; xdotool key Tab; xdotool type newpassword1; xdotool key Return; sleep 1.5
import -window root $SEC/screenshots/changepw-done.png
xdotool key Return; sleep 1
import -window root $SEC/screenshots/security-after-changepw.png
xdotool key alt+l; sleep 1.5                                  # Log Off... -> Log Off Windows over the Winlogon desktop
import -window root $SEC/screenshots/security-logoff.png
xdotool key Escape; sleep 1
xdotool key alt+s; sleep 1.5                                  # Shut Down...
import -window root $SEC/screenshots/security-shutdown.png
xdotool key Escape; sleep 1
import -window root $SEC/screenshots/security-back.png
kill $P
grep -v -i "theme pars\|deprecat\|^  " $E/sec.log | grep -v "^$" | head
