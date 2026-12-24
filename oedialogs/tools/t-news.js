await closeAll();
await trustTestCA(); const o = [];
for (const [host, login] of [["news.example.com", true], ["news.plain.example", false]]) {
  run("account.new", { type: "news" }); const w = await dlg(); const t = () => w.document.querySelector(".wzt").textContent;
  o.push(t()); page(w).set(2186, "Alex Morgan"); press(w, "Next >"); await sleep(300); o.push(t(), page(w).get(2187)); page(w).set(2187, "alex@example.com"); press(w, "Next >"); await sleep(300);
  o.push(t()); page(w).set(2188, host); page(w).set(2195, login); press(w, "Next >"); await sleep(300); o.push(t());
  if (login) { page(w).set(2110, "alex"); page(w).set(2111, "test-password"); if (args[0]) return o; press(w, "Next >"); await sleep(300); o.push(t()); }
  press(w, "Finish"); for (let i = 0; i < 60 && !w.closed; i++) { if (boxes().length) { o.push(boxText(boxes()[0])); press(boxes()[0], args[0] == "no" ? "No" : "Yes"); await sleep(400); if (args[0] == "no") break; continue; } await sleep(250); }
  o.push(w.closed ? "created" : "still open"); await closeAll();
}
const s = MailServices.accounts.accounts.map(a => a.incomingServer).find(s => s.hostname == "news.example.com");
if (s) { const names = []; await new Promise(r => { const n = s.QueryInterface(Ci.nsINntpIncomingServer); n.startPopulating?.(null, true, false); win.setTimeout(r, 2500); }); o.push("sub ui: " + s.hostname); }
return o;
