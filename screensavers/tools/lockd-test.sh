#!/bin/bash
# Password-protected flow: xfce4-screensaver activates/deactivates the saver; paneless-screensaver-lockd
# must run the lock command (stubbed) once, after dismissal; and must force /lock/enabled back off.
D=$(dirname "$0"); T=/tmp/paneless-scratch/ss
mkdir -p $T/apps $T/libexec; cp $D/../rootfs/usr/share/applications/screensavers/*.desktop $T/apps/
ln -sf /opt/usr/local/bin/paneless-ssaver $T/libexec/paneless-ssaver; rm -f $T/home/locked
EXTRA_BINDS="--ro-bind $T/apps /usr/share/applications/screensavers --ro-bind $T/libexec /usr/libexec/xfce4-screensaver" \
$D/ub.sh -r 1200x800 dbus-run-session -- bash -c '
  xfconfd >/dev/null 2>&1 & sleep 0.5
  paneless-screensaver-apply --saver mystify --wait 1 --password on
  xfconf-query -c xfce4-screensaver -p /lock/enabled -s true     # what an old cpl2 build would write
  xfce4-screensaver >/dev/null 2>&1 & sleep 1.5
  PANELESS_LOCK_CMD="sh -c \"date +%s.%N >> /home/User/locked\"" paneless-screensaver-lockd & sleep 1
  echo "lock/enabled after lockd start: $(xfconf-query -c xfce4-screensaver -p /lock/enabled)"
  xfce4-screensaver-command --activate; sleep 2
  echo "locked while active: $(cat /home/User/locked 2>/dev/null | wc -l)"
  xfce4-screensaver-command --deactivate; sleep 1.5
  echo "locked after dismiss: $(cat /home/User/locked 2>/dev/null | wc -l)"
  paneless-screensaver-apply --password off
  xfce4-screensaver-command --activate; sleep 1; xfce4-screensaver-command --deactivate; sleep 1
  echo "locked after unprotected cycle: $(cat /home/User/locked 2>/dev/null | wc -l)"
  paneless-screensaver-apply --saver none; paneless-screensaver-apply --query
' 2>&1 | grep -E "^(lock|Saver|Wait|Password)"
pkill -f "^/usr/bin/python3 /usr/libexec/xfce4-screensaver/paneless-ssaver"; pkill -f "^xfce4-screensaver$"; pkill -f "paneless-screensaver-lockd$"; pkill -f "^/usr/lib/x86_64-linux-gnu/xfce4/xfconf/xfconfd"; true
