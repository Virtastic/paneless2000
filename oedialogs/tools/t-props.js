// opens the property sheet of the account named args[0] on page args[1]; prints what the page's controls hold
await closeAll(); run("tools.accounts"); const w = await dlg(); await sleep(300);
w.document.querySelector ? 0 : 0; const b = [...w.document.querySelectorAll("button")].find(x => x.textContent.trim() == "Properties");
win.setTimeout(() => b.click(), 0); await sleep(900); const d = dlgs().at(-1); if (d == w) return "no sheet";
const tabs = [...d.document.querySelectorAll(".tabs .tab")]; const i = +(args[1] || 0);
tabs[i].dispatchEvent(new d.MouseEvent("mousedown", { bubbles: true, button: 0 })); await sleep(300);
return [d.document.title, d.innerWidth, d.innerHeight, tabs.map(t => t.textContent)];
