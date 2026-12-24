// what each command opens when a piece is left out (run-pieces.sh); prints command -> window
const o = [], url = w => w.location.href.split("/").at(-1) + (w.arguments?.[0]?.dlg ? ":" + w.arguments[0].dlg : ""), tm = win.document.getElementById("tabmail"); await closeAll(); await sleep(1200); await closeAll();
for (const [c, a] of [["account.new", { type: "mail" }], ["tools.accounts"], ["folder.new"], ["rules.mail"], ["tools.options"], ["tools.addressbook"], ["find.people"], ["find.message"], ["help.about"], ["view.columns"], ["identity.manage"]]) {
  const t = tm.tabInfo.length, before = new Set(wins()); let e = OE.enabled ? OE.enabled(c, win) : true; if (e) win.setTimeout(() => { try { OE.run(c, win, a); } catch (x) { o.push(c + " EXC " + x); } }, 0); await sleep(1300);
  const n = wins().filter(w => !before.has(w)).map(url), s = [...tm.tabInfo].slice(t).map(x => "tab " + (x.mode?.name || "?")), sub = [...win.document.querySelectorAll("dialog[open], account-hub-container")].map(x => "in-window " + (x.id || x.localName)); o.push(c + " -> " + (!e ? "greyed" : [...n, ...s, ...sub].join(" + ") || "nothing"));
  for (const w of wins()) if (!before.has(w)) { if (w.arguments?.[0]?.wizard) w.arguments[0].wizard.done = true; w.close(); } while (tm.tabInfo.length > t) tm.closeTab(tm.tabInfo.at(-1)); for (const d of win.document.querySelectorAll("dialog[open]")) d.close(); await sleep(300);
}
return o;
