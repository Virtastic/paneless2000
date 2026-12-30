#!/bin/bash
# start the behaviour test page (behave.html) in the running harness: fake microphone and camera, xdg-open only writes a log
cd "$(dirname "${BASH_SOURCE[0]}")/.."; T=/tmp/paneless-scratch/dcw/run-${NAME:-disc}; cp tools/behave.html $T/test/
tools/d.sh stop; rm -f $T/opened.log $T/err.txt; tools/push.sh
tools/run.sh in 'printf "#!/bin/sh\necho \"\$*\" >> /tmp/t/opened.log\n" > /usr/bin/xdg-open; chmod +x /usr/bin/xdg-open; '"${CLEAN:+rm -rf ~/.config/paneless/discord;}"' mkdir -p ~/.config/paneless/discord; cp -n /usr/share/paneless/discord/xulstore.json ~/.config/paneless/discord/; cp /tmp/k/dbg.js ~/.config/paneless/discord/user.js; echo "user_pref(\"media.navigator.streams.fake\", true);user_pref(\"media.navigator.permission.fake\", true);" >> ~/.config/paneless/discord/user.js'
tools/run.sh bg "MOZ_REMOTE_ALLOW_SYSTEM_ACCESS=1 PANELESS_DISCORD_URL='${1:-http://127.0.0.1:28412/behave.html}' paneless-discord --marionette --remote-allow-system-access >/tmp/t/ff.log 2>&1 & echo \$! > /tmp/t/ff.pid; wait" >/dev/null; sleep ${2:-7}
tools/run.sh in 'pgrep -f "firefox.*discord" | head -1 > /tmp/t/ffpid; cat /tmp/t/ffpid; cat /tmp/t/err.txt 2>/dev/null'
