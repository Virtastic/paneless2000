#!/bin/bash
# host.sh ROOT NAME OUT
cd "$(dirname "$0")"; O=$PWD/$3; mkdir -p $O; rm -f $O/ready $O/disp
Xvfb -displayfd 5 -screen 0 1280x1024x24 +extension RANDR -nolisten tcp 5>$O/disp >/dev/null 2>&1 & X=$!; until [ -s $O/disp ]; do sleep .1; done; sleep .3; D=:$(cat $O/disp)
bwrap --die-with-parent --unshare-pid --ro-bind $PWD/$1 / --dev /dev --proc /proc --tmpfs /tmp --tmpfs /run --tmpfs /home --ro-bind /tmp/.X11-unix /tmp/.X11-unix --bind $O /out --ro-bind $PWD/passwd-$1 /etc/passwd --ro-bind $PWD/group-$1 /etc/group --dir /run/user/1000 --ro-bind $PWD/sess.sh /srv/sess.sh \
  --clearenv --setenv DISPLAY $D --setenv PATH /usr/local/bin:/usr/bin:/bin:/usr/sbin --setenv XDG_CONFIG_DIRS /etc/xdg/xdg-xubuntu:/etc/xdg --setenv XDG_DATA_DIRS /usr/share/xfce4:/usr/local/share:/usr/share --setenv HOME /home/User --setenv XDG_RUNTIME_DIR /run/user/1000 --setenv LANG en_US.UTF-8 --setenv LC_ALL C.UTF-8 \
  dbus-run-session -- bash /srv/sess.sh $2 > $O/log 2>&1 & B=$!
for i in 1 2 3 4 5; do for k in $(seq 600); do [ -s $O/ready ] && break; kill -0 $B 2>/dev/null || break; sleep .1; done; DISPLAY=$D import -window root $O/$i.png; rm -f $O/ready; done
wait $B; kill $X
