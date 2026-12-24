#!/bin/bash
# presses real keys in the main window and lists what opened after each: tools/tb-keys.sh out-prefix key...
cd "$(dirname "$0")/.."; export APP=tb; pre=$1; shift
for k in "$@"; do
  tools/run.sh x bash -c 'w=$(xdotool search --name "Outlook Express" | tail -1); xdotool windowactivate --sync $w 2>/dev/null; xdotool key --clearmodifiers '"$k"; sleep 1.2
  echo "== $k: $(tools/run.sh js 'const tm = win.document.getElementById("tabmail"), r = wins().filter(w => w != win).map(w => w.location.href.replace(/.*content\//, "") + "|" + w.document.title), t = tm.tabInfo.map(t => t.mode.name).join(); const extra = [];
   if (win.document.getElementById("mail-menubar")?.getClientRects().length) extra.push("tb-menubar"); for (const p of win.document.querySelectorAll("panel, menupopup")) if (p.state == "open") extra.push("popup#" + p.id); const f = win.document.activeElement; extra.push("focus:" + (f?.id || f?.localName));
   const q = tm.currentAbout3Pane?.document.getElementById("quick-filter-bar"); if (q && q.getClientRects().length) extra.push("quickfilter");
   if (win.fullScreen) extra.push("fullscreen"); return [t, ...r, ...extra].join("  ");')"
  tools/run.sh shot "$pre-$k.png"
  tools/run.sh x xdotool key Escape; sleep 0.2
  tools/run.sh js 'if (win.fullScreen) win.fullScreen = false; for (const w of wins()) if (w != win) w.close(); const tm = win.document.getElementById("tabmail"); while (tm.tabInfo.length > 1) tm.closeTab(tm.tabInfo.at(-1)); return null'
done
