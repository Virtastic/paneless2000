#!/bin/bash
# test driver: tools/d.sh start [url] | stop | shot f.png [WxH+X+Y] | log | go      (inside a running tools/run.sh harness)
R="$(dirname "${BASH_SOURCE[0]}")/run.sh"; N=/tmp/paneless-scratch/dcw/run-${NAME:-disc}
case "$1" in
start) "$R" in "mkdir -p ~/.config/paneless/discord; cp -n /usr/share/paneless/discord/xulstore.json ~/.config/paneless/discord/; cp /tmp/k/dbg.js ~/.config/paneless/discord/user.js; echo ok" >/dev/null
  "$R" bg "MOZ_REMOTE_ALLOW_SYSTEM_ACCESS=1 ${2:+PANELESS_DISCORD_URL='$2'} paneless-discord --marionette --remote-allow-system-access >/tmp/t/ff.log 2>&1 & echo \$! > /tmp/t/ff.pid; wait" >/dev/null;;
stop) "$R" in 'p=$(cat /tmp/t/ff.pid); kill $p; for i in $(seq 40); do kill -0 $p 2>/dev/null || break; sleep .2; done; kill -9 $p 2>/dev/null; true';;
shot) "$R" shot "$2"; [ -n "$3" ] && magick "$2" -crop "$3" +repage "$2";;
log) grep -v 'ALSA\|^$' $N/ff.log | tail -${2:-40};;
esac
