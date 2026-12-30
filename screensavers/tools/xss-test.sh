#!/bin/bash
# End-to-end test with the real xfce4-screensaver 4.20.1 from the Xubuntu 26.04 image:
# xfconfd + marco + xfce4-screensaver in a private dbus session on the private Xvfb, select a saver
# with paneless-screensaver-apply, activate it, screenshot what xfce4-screensaver shows.
#   xss-test.sh <id> out.png [seconds]
D=$(dirname "$0"); S=/tmp/paneless-scratch; T=$S/ss
mkdir -p $T/apps; rm -f $T/apps/*.desktop
for f in $D/../rootfs/usr/share/applications/screensavers/*.desktop; do
  cp $f $T/apps/; done
mkdir -p $T/libexec; ln -sf /opt/usr/local/bin/paneless-ssaver $T/libexec/paneless-ssaver
EXTRA_BINDS="--ro-bind $T/apps /usr/share/applications/screensavers --ro-bind $T/libexec /usr/libexec/xfce4-screensaver" RES=${RES:-1200x800} \
  $D/ub.sh -r ${RES:-1200x800} dbus-run-session -- bash -c "
    xfconfd >/dev/null 2>&1 & sleep 0.5
    LD_LIBRARY_PATH=/srv /tmp/x/bin/marco --no-composite >/dev/null 2>&1 &
    paneless-screensaver-apply --saver $1 --wait 1 --password off
    paneless-screensaver-apply --query
    xfce4-screensaver --debug >/home/User/xss.log 2>&1 & sleep 2
    xfce4-screensaver-command --activate; sleep ${3:-4}
    xfce4-screensaver-command --query
    ps -eo args | grep '[p]aneless-ssaver $1' | sed 's/^/hack processes: /'
    sleep 30" > $T/xss.log 2>&1 &
BW=$!
sleep $((${3:-4} + 5))
DISPLAY=$(cat $T/display) import -window root "$2"
kill $BW; pkill -f "^/usr/bin/python3 /usr/libexec/xfce4-screensaver/paneless-ssaver"; pkill -f "^xfce4-screensaver --debug"; pkill -f "^/tmp/x/bin/marco"; pkill -f "^/usr/lib/x86_64-linux-gnu/xfce4/xfconf/xfconfd"
cat $T/xss.log
