#!/bin/bash
# opens surfaces one at a time and photographs them: tools/tb-shots.sh outdir < list ("name <TAB> js to open"); closes everything after each
cd "$(dirname "$0")/.."; export APP=tb; out=$1; mkdir -p "$out"
while IFS=$'\t' read -r n js; do [ -z "$n" ] && continue
  tools/run.sh js "win.setTimeout(() => { try { const r = (() => { $js })(); r?.catch?.(e => dump('OPENERR ' + e + '\n')); } catch (e) { dump('OPENERR ' + e + '\n'); } }, 0); await sleep(${WAIT:-1600}); return null" >/dev/null
  tools/run.sh shot "$out/$n.png"; tools/run.sh x bash -c "import -frame -window \$(xdotool getactivewindow) $out/w-$n.png" 2>/dev/null
  echo "$n: $(tools/run.sh js 'const tm = win.document.getElementById("tabmail"); const r = wins().filter(w => w != win).map(w => w.location.href.replace(/.*content\//, "") + "|" + w.document.title); for (const w of wins().filter(w => w != win).reverse()) { try { w.close(); } catch (e) {} } const t = tm.tabInfo.map(t => t.mode.name).join(); while (tm.tabInfo.length > 1) tm.closeTab(tm.tabInfo.at(-1)); await sleep(200); return t + "  " + r.join("  ") + (wins().length > 1 ? "  STILL " + wins().length : "")')"
done
