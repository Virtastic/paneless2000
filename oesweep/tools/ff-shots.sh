#!/bin/bash
# pictures of Internet Explorer's surfaces: ff-shots.sh <outdir>   (harness running: APP=ff tools/run.sh start)
FD="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; O=$1; mkdir -p "$O"; export APP=ff NAME=${NAME:-ff}; R="$FD/tools/run.sh"
s() { sleep "${2:-0.5}"; "$R" shot "$O/$1.png"; }
js() { "$R" js "$1" 2>&1 | head -${2:-3}; }
key() { "$R" x xdotool key --clearmodifiers "$@"; }
js 'win.moveTo(20,10); win.resizeTo(800,600); await nav("http://example.com/")'
for m in file-menu edit-menu view-menu bookmarksMenu tools-menu helpMenu; do js "win.document.getElementById('$m').openMenu(true)"; s menu-$m 0.4; js "win.document.getElementById('$m').openMenu(false)"; done
js 'const b=win.gBrowser.selectedBrowser.getBoundingClientRect(); const u=win.windowUtils; return ""'
"$R" x xdotool mousemove 300 300 click 3; s ctx-page; key Escape
"$R" x xdotool mousemove 60 216 click 3; s ctx-link; key Escape
key ctrl+f; s find; key Escape
key ctrl+t; s newtab 0.8; js 'const t=win.gBrowser.tabs; if(t.length>1) win.gBrowser.removeTab(win.gBrowser.selectedTab)'
key ctrl+b; s fav-bar 1; key ctrl+b; key ctrl+h; s hist-bar 1; key ctrl+h
js 'await nav("https://example.com/")'; s err-cert
js 'await nav("http://nosuch.invalid/")'; s err-dns
js 'await nav("http://127.0.0.1:81/")'; s err-refused
js 'await nav("http://example.com/redir")'; s err-redir
js 'await nav("http://example.com/js?pop")'; s popup-blocked 1
js 'const b=win.gBrowser.selectedBrowser; const p=win.document.getElementById("a"); b.browsingContext.currentWindowGlobal; return ""'
