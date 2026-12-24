// hides one IMAP folder and subscribes to a newsgroup, then reads the state back
await closeAll(); const o = []; const A = MailServices.accounts;
run("folder.imap", {}); let w = await dlg(); await sleep(2500); let L = [...w.document.querySelectorAll(".pg")][0].page; const list = x => [...x.document.querySelectorAll(".lv")].at(-1);
const row = (x, t) => [...list(x).querySelectorAll(".lvr")].find(r => r.textContent == t); const down = (x, r) => r.dispatchEvent(new x.MouseEvent("mousedown", { bubbles: true, button: 0 }));
down(w, row(w, "Receipts")); await sleep(100); press(w, "Hide"); let b = await box(); o.push(boxText(b)); press(b, "Yes"); await sleep(300); press(w, "OK"); await sleep(1500); o.push(dlgs().map(x => x.document.title));
const s = A.accounts.find(a => a.incomingServer.type == "imap").incomingServer; o.push(s.rootFolder.descendants.map(f => f.name));
run("news.groups", {}); w = await dlg(); await sleep(2500); if (!w.document.querySelector("input.ed")) return [o, w.document.title, w.location.href, w.closed, w.document.body?.innerHTML.slice(0, 500)]; w.document.querySelectorAll("input.ed")[0].value = "windows"; fire(w.document.querySelectorAll("input.ed")[0], "input"); await sleep(200); o.push([...list(w).querySelectorAll(".lvr")].map(r => r.textContent)); down(w, row(w, "comp.test.windows")); await sleep(100); press(w, "Subscribe"); await sleep(200); press(w, "OK"); await sleep(1200);
o.push(A.accounts.filter(a => a.incomingServer.type == "nntp").map(a => a.incomingServer.rootFolder.subFolders.map(f => f.name))); await closeAll(); return o;
