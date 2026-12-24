// error paths of the wizard. args: none
await trustTestCA(); const o = [];
const go = async (mail, type, inc, out, user, pw) => {
  run("account.new", { type: "mail" }); const w = await dlg(); const pt = () => w.document.querySelector(".wzt").textContent;
  page(w).set(2186, "Alex Morgan"); press(w, "Next >"); await sleep(300); page(w).set(2187, mail); press(w, "Next >");
  for (let i = 0; i < 150 && pt() != "E-mail Server Names"; i++) await sleep(200);
  if (type) { page(w).set(2226, type); page(w).set(2188, inc); page(w).set(2190, out); }
  press(w, "Next >"); await sleep(300);
  if (page(w).key == "a2210") { page(w).set(2110, user); page(w).set(2111, pw); press(w, "Next >"); await sleep(300); }
  press(w, "Finish"); return w;
};
const waitBox = async (w, n = 400) => { for (let i = 0; i < n; i++) { if (boxes().length) { await sleep(300); return boxText(boxes().at(-1)); } if (w.closed) return "(closed)"; await sleep(200); } return "(nothing) " + (w.document.querySelector(".st.abs")?.textContent); };
const ans = async t => { press(boxes().at(-1), t); await sleep(700); };
let w;
if (args[0] == "badpw") { w = await go("alex@example.com", null, 0, 0, "alex@example.com", "wrong"); o.push(await waitBox(w)); await ans("Yes"); o.push(w.document.querySelector(".wzt").textContent); }
if (args[0] == "plain") { w = await go("alex@plain.example", "imap", "mail.plain.example", "mail.plain.example", "alex", "test-password"); o.push(await waitBox(w)); o.push([...boxes().at(-1).document.querySelectorAll("button")].map(b => b.textContent + (b.className ? "*" : ""))); await ans(args[1] || "No"); o.push(await waitBox(w, 60)); }
if (args[0] == "noserver") { w = await go("alex@nowhere.invalid", "pop3", "mail.nowhere.invalid", "mail.nowhere.invalid", "alex", "test-password"); o.push(await waitBox(w)); await ans("No"); o.push(w.document.querySelector(".wzt").textContent); }
if (args[0] == "cancel") { w = await go("alex@test.test", "imap", "imap.test.test", "smtp.test.test"); await sleep(3000); const b = wins().find(x => /browserRequest/.test(x.location.href)); o.push(b.document.title); b.document.getElementById("key_close").doCommand?.(); b.setTimeout(() => b.cancelRequest(), 0); o.push(await waitBox(w)); await ans("No"); o.push(w.document.querySelector(".wzt").textContent); }
if (args[0] == "abort") { w = await go("alex@test.test", "imap", "imap.test.test", "smtp.test.test"); await sleep(3000); press(w, "Cancel"); await sleep(1500); o.push(wins().map(x => x.location.href), w.document.querySelector(".wzt")?.textContent, [...w.document.querySelectorAll("button")].map(b => b.textContent + b.disabled)); }
if (args[0] == "manual") { w = await go("alex@example.com", args[1], args[1] == "imap" ? "mail.example.com" : "pop.example.com", "mail.example.com", "alex", "test-password"); o.push(await waitBox(w, 300)); }
await closeAll(); return o;
