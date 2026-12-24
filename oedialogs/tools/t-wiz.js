await closeAll();
await trustTestCA();
run("account.new", { type: "mail" }); let w = await dlg(); const o = [];
const st = () => { const p = page(w); return { title: w.document.querySelector(".wzt").textContent, key: p.key }; };
page(w).set(2186, "Alex Morgan"); press(w, "Next >"); await sleep(300);
page(w).set(2187, args[0]); press(w, "Next >");
for (let i = 0; i < 100 && st().title != "E-mail Server Names"; i++) await sleep(200);
let p = page(w); o.push([st().title, p.get(2226), p.get(2188), p.get(2190)]);
if (args[1]) { p.set(2226, args[1]); p.set(2188, args[2]); p.set(2190, args[3]); await sleep(100); }
press(w, "Next >"); await sleep(400); o.push(st());
if (page(w).key == "a2210") { page(w).set(2110, args[4] || page(w).get(2110)); page(w).set(2111, "test-password"); o.push(["user", page(w).get(2110)]); press(w, "Next >"); await sleep(300); o.push(st()); }
o.push(page(w).get(2281));
if (args.includes("finish")) { press(w, "Finish"); for (let i = 0; i < 60 && !w.closed; i++) await sleep(250); o.push(w.closed ? "created" : "still open"); }
return o;
