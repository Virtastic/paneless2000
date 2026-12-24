await closeAll();
// Gmail with a made-up address: which servers are chosen, and does Google's own page open? Types nothing, signs in to nothing.
const o = []; run("account.new", { type: "mail" }); const w = await dlg(); const t = () => w.document.querySelector(".wzt").textContent;
page(w).set(2186, "Alex Morgan"); press(w, "Next >"); await sleep(300); page(w).set(2187, args[0]); press(w, "Next >");
for (let i = 0; i < 150 && t() != "E-mail Server Names"; i++) await sleep(200);
o.push([page(w).get(2226), page(w).get(2188), page(w).get(2190)]); press(w, "Next >"); await sleep(400);
const c = w.arguments[0].state.c; o.push(t(), page(w).get(2281), { in: [c.incoming.hostname, c.incoming.port, c.incoming.socketType, c.incoming.auth, c.incoming.username], out: [c.outgoing.hostname, c.outgoing.port, c.outgoing.socketType, c.outgoing.auth, c.outgoing.username], source: c.source });
return o;
