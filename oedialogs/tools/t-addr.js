// Address Book windows. step 1: fill the book and open the window; other steps open one dialog each; "close" closes them
const B = ChromeUtils.importESModule("chrome://paneless-oe/content/dialogs/book.sys.mjs"), st = args[0], bw = () => Services.wm.getMostRecentWindow("paneless:addressbook");
if (st == "1") {
  await closeAll(); const P = (first, last, email, o = {}) => { const f = B.read(B.newCard()); Object.assign(f, { first, last, display: first + " " + last, emails: [{ v: email, def: true }], ...o }); return B.save(B.newCard(), f); };
  const l = [P("Alex", "Morgan", "alex@example.com", { homePhone: "(212) 555-0143", home: { street: "12 Main Street\nApartment 4", city: "Anytown", state: "NY", zip: "10001", country: "USA", def: true, web: "http://www.example.com/" }, company: "Example, Inc.", job: "Manager", workPhone: "(212) 555-0100", department: "Sales", emails: [{ v: "alex@example.com", def: true }, { v: "alex.morgan@example.org", def: false }], children: ["Jamie"], spouse: "Robin", birthday: "1970-05-01" }), P("Jordan", "Lee", "jordan@example.net", { workPhone: "(415) 555-0111" }), P("Pat", "Smith", "pat@example.net", { homePhone: "(718) 555-0122" }), P("Sam", "Taylor", "sam@example.org"), P("Kim", "Young", "kim@example.org")];
  B.saveGroup(null, B.main(), { name: "Employees", notes: "", members: l.slice(0, 3) }); B.newFolder("Vendors"); run("tools.addressbook"); for (let i = 0; i < 40 && !bw()?.ab; i++) await sleep(100); await sleep(500); const w = bw(); w.ab.lv.select(w.ab.lv.rows[2]); w.ab.lv.el.focus(); return { title: w.document.title, rows: w.ab.lv.rows.map(r => r.cells.join("|")), tree: w.ab.tv.flat().map(x => x[0].label), size: [w.outerWidth, w.outerHeight], tabs: win.document.getElementById("tabmail").tabInfo.length };
}
const w = bw(), later = f => { win.setTimeout(f, 0); }; 
if (st == "row") { const r = w.ab.lv.rows.find(r => r.cells[0] == args[1]); w.ab.lv.select(r); return !!r; }
if (st == "run") { later(() => w.ab.run(args[1])); await sleep(900); return dlgs().map(x => x.document.title); }
if (st == "tab") { const d = dlgs().at(-1); d.document.querySelectorAll(".tab")[+args[1]].dispatchEvent(new d.MouseEvent("mousedown", { bubbles: true })); await sleep(200); return "ok"; }
if (st == "cmd") { later(() => run(args[1], args[2] ? JSON.parse(args[2]) : undefined)); await sleep(1000); return dlgs().map(x => x.document.title); }
if (st == "view") { w.ab.menu("View"); w.ab.menu("View").find(i => i && i.l && i.l.replace("&", "").startsWith(args[1])).fn(); await sleep(200); return "ok"; }
if (st == "close") { for (const d of dlgs().reverse()) { d.close(); await sleep(150); } return dlgs().length; }
if (st == "press") { press(boxes().at(-1) || dlgs().at(-1), args[1]); await sleep(500); return [boxText(boxes().at(-1)), dlgs().map(x => x.document.title)]; }
if (st == "set") { const p = page(dlgs().at(-1)); for (let i = 1; i < args.length; i += 2) { p.set(+args[i], args[i + 1]); (p.$(+args[i]).input || p.$(+args[i]).el).dispatchEvent(new (p.el.ownerGlobal.Event)("input", { bubbles: true })); } return "ok"; }
if (st == "list") return { rows: w.ab.lv.rows.map(r => r.cells.join("|")), tree: w.ab.tv.flat().map(x => x[0].label), status: w.document.getElementById("ab-status").textContent };
