#!/bin/bash
# plymouth-shot.sh OUT WxH MODE COMMAND...   e.g. plymouth-shot.sh a.png 1280x1024 boot display-message --text=hello
# Runs plymouthd's X11 renderer in a private Xvfb and namespace with the patched script, sends one plymouth command, takes a picture.
OUT=$1 RES=$2 MODE=$3; shift 3
H=$(cd "$(dirname "$0")/.." && pwd); T=$(mktemp -d /tmp/paneless-scratch/popups/ply.XXXX); N=$((60 + RANDOM % 30))
mkdir -p $T/theme $T/run; cp $H/../plymouth/paneless.plymouth $H/../plymouth/rendered/*-$RES*.png $T/theme/; cp ${SCRIPT:-$H/work/patched/plymouth/paneless.script} $T/theme/paneless.script
printf '[Daemon]\nTheme=paneless\nDeviceScale=1\nShowDelay=0\n' > $T/plymouthd.conf
Xvfb :$N -screen 0 ${RES}x24 -nolisten tcp >/dev/null 2>&1 & X=$!
sleep 1
cat > $T/in.sh <<E2
export DISPLAY=:$N
python3 -c "import pty,os,time; m,s=pty.openpty(); open('/mnt/tty','w').write(os.ttyname(s)); time.sleep(15)" & sleep .4   # plymouthd wants a terminal of its own
plymouthd --mode=$MODE --no-daemon --tty=\$(cat /mnt/tty) --debug --debug-file=/mnt/debug.log --kernel-command-line="quiet splash" >/mnt/out.log 2>&1 &
sleep 2; plymouth show-splash; sleep 1; plymouth "\$@"; sleep 1; import -window root /mnt/shot.png; plymouth quit
E2
bwrap --unshare-user --uid 0 --gid 0 --unshare-pid --unshare-net --die-with-parent --ro-bind / / --dev-bind /dev /dev --proc /proc --bind $T/run /run --bind /tmp/.X11-unix /tmp/.X11-unix \
  --tmpfs /usr/share/plymouth/themes --ro-bind $T/theme /usr/share/plymouth/themes/paneless --ro-bind $T/plymouthd.conf /etc/plymouth/plymouthd.conf --bind $T /mnt \
  bash /mnt/in.sh "$@"
kill $X; cp $T/shot.png "$OUT" && { [ -n "$KEEP" ] && echo $T || rm -rf $T; }
