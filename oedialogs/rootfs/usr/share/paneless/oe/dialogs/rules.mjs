// Message Rules, Rule Editor and its value dialogs, Apply Rules, Blocked Senders.
const { callAfter } = ChromeUtils.importESModule("chrome://paneless-oe/content/dialogs/open.sys.mjs");
import { OE, MailServices, Page, TabBox, ListView, scrollbars, X, Y, el, px, title, size, msg, ask, child, dialog, ui, cap, close, setText, arg, strip, focusFirst } from "chrome://paneless-oe/content/dialogs/engine.mjs";
import { folderName } from "chrome://paneless-oe/content/dialogs/folders.mjs";
const R = ChromeUtils.importESModule("chrome://paneless-oe/content/dialogs/rules.sys.mjs");
const own = () => arg.owner || Services.wm.getMostRecentWindow("mail:3pane"), label = uri => { const f = MailServices.folderLookup.getFolderForURL(uri); return f ? folderName(f) : null; };
/** sunken description field; onlink(id) for the blue values */
function desc(p, id = 500) {
  const c = p.c[id], e = px(el("div", "rd", p.el, { tabIndex: 0 }), c.x, c.y, c.w, c.h); c.el.hidden = true; scrollbars(e);
  return { el: e, show(r, onlink) { e.textContent = ""; if (!r) { e.textContent = "\nThere is no rule selected."; return; } r.label = label; for (const [t, l] of R.describe(r)) { const s = el("span", l && onlink ? "lk" : l ? "lk" : "", e); s.textContent = t; if (l && onlink) { s.dataset.id = l; s.addEventListener("click", () => onlink(l)); } } delete r.label; } };
}
const copy = r => ({ ...r, conds: r.conds.map(c => ({ ...c, v: Array.isArray(c.v) ? [...c.v] : c.v })), acts: r.acts.map(c => ({ ...c, v: Array.isArray(c.v) ? [...c.v] : c.v })) });
const fresh = (t, list) => { let n = 1; while (list.some(r => r.name == `New ${t == "news" ? "News" : "Mail"} Rule #${n}`)) n++; return { name: `New ${t == "news" ? "News" : "Mail"} Rule #${n}`, enabled: true, and: true, conds: [], acts: [] }; };

export function main(a) {
  cap.help = true; const w = X(314), h = Y(248), d = new Page(document.body, "o161", { hide: [129] }), t = d.c[129]; size(w, h); title("Message Rules");
  const box = new TabBox(document.body, t.x, t.y, t.w, t.h, ["Mail Rules", "News Rules", "Blocked Senders"]), pages = [], state = {};
  for (const [i, k] of ["mail", "news"].entries()) {
    const p = new Page(box.page, "o201", { dx: 8, dy: 11, text: i ? { 139: "&These rules will be applied to News messages." } : {}, lists: { 128: { header: false, icons: false, checks: true, full: true } } }); pages.push(p); p.el.classList.add("in"); const L = p.c[128].list, D = desc(p), S = state[k] = { rules: R.load(k), dirty: false };
    const cur = () => L.current?.data, draw = r => { L.items = S.rules.map(x => ({ cells: [x.name], check: x.enabled, data: x })); L.select(L.items.find(x => x.data == r) || null); if (!r) up(); };
    const up = () => { const r = cur(), n = S.rules.indexOf(r); p.enable([132, 138, 131], !!r); p.enable(133, n > 0); p.enable(134, !!r && n < S.rules.length - 1); p.enable(137, S.rules.length > 0); D.show(r, r?.foreign ? null : id => { const c = copy(r); if (value(c, id, k)) put(r, c); }); };
    const put = (old, r) => { const n = S.rules.indexOf(old); n < 0 ? S.rules.push(r) : S.rules.splice(n, 1, r); S.dirty = true; draw(r); };
    const edit = r => { if (r?.foreign) return foreign(r); const o = child("rules-edit", { kind: k, rule: r ? copy(r) : fresh(k, S.rules), isNew: !r, names: S.rules.filter(x => x != r).map(x => x.name) }); if (o.result) put(r, o.result); };
    const foreign = r => { const f = Object.values(r.raw)[0], o = { filter: f, filterList: f.filterList }; own().openDialog("chrome://messenger/content/FilterEditor.xhtml", "FilterEditor", "chrome,modal,titlebar,resizable,centerscreen", o); if (o.refresh) { f.filterList.saveToDefaultFile(); S.rules = R.load(k); draw(null); } };
    L.onselect = up; L.oncheck = x => { x.data.enabled = x.check; S.dirty = true; up(); }; L.ondbl = x => edit(x.data);
    p.on(130, () => edit(null)); p.on(132, () => edit(cur())); p.on(138, () => { const c = copy(cur()); if (c.foreign) { msg("Rules that were made in the advanced editor are copied there. Click Advanced."); return; } c.name = "Copy of " + c.name; delete c.raw; delete c.key; put(null, c); });
    p.on(131, () => { const r = cur(); if (!ask(`Are you sure you want to remove the rule named '${r.name}'?`)) return; const n = S.rules.indexOf(r); S.rules.splice(n, 1); S.dirty = true; draw(S.rules[Math.min(n, S.rules.length - 1)]); });
    const mv = q => () => { const r = cur(), n = S.rules.indexOf(r); S.rules.splice(n, 1); S.rules.splice(n + q, 0, r); S.dirty = true; draw(r); }; p.on(133, mv(-1)); p.on(134, mv(1));
    p.on(137, () => child("rules-apply", { kind: k, rules: S.rules, folder: arg.folder })); S.draw = draw; draw(S.rules[0]); S.edit = edit;
  }
  { const p = new Page(box.page, "o204", { dx: 8, dy: 11, text: { 132: "Messages from &senders in the list below will automatically be moved to the Deleted Items folder (for Mail messages) and/or not displayed (for Newsgroup messages)." }, lists: { 131: { cols: [{ t: "Mail", w: 44 }, { t: "News", w: 44 }, { t: "E-mail Address/Domain Name", w: 250 }], icons: false, full: true, sort: false } } }); p.el.classList.add("in"); pages.push(p);
    const L = p.c[131].list, S = state.blocked = { list: R.blocked(), dirty: false }, draw = b => { L.items = S.list.map(x => ({ cells: ["", "", x.a], data: x })); for (const r of L.items) [["mail", 0], ["news", 1]].forEach(([k, i]) => { const c = el("span", "lvc" + (r.data[k] ? " on" : ""), r.el.cells[i]); c.dataset.k = k; }); L.select(L.items.find(x => x.data == b) || null); if (!b) up(); }, up = () => p.enable([130, 129], !!L.current);
    L.el.addEventListener("mousedown", ev => { const c = ev.target.closest(".lvc"), r = ev.target.closest(".lvr")?.row; if (!c || !r) return; ev.stopImmediatePropagation(); const b = r.data, k = c.dataset.k; if (b[k] && !b[k == "mail" ? "news" : "mail"]) { msg("In order to block a sender you must select at least one option (Mail or news)."); return; } b[k] = !b[k]; S.dirty = true; draw(b); }, true);
    L.onselect = up; const edit = b => { const o = child("rules-block", { item: b ? { ...b } : { a: "", mail: true, news: false } }); if (!o.result) return; const n = S.list.findIndex(x => x != b && x.a.toLowerCase() == o.result.a.toLowerCase()); if (n >= 0) { if (!ask(`The Blocked Sender '${S.list[n].a}' already exists in the list.  Are you sure you want to replace '${S.list[n].a}'`)) return; S.list.splice(n, 1); } b ? S.list.splice(S.list.indexOf(b), 1, o.result) : S.list.push(o.result); S.dirty = true; draw(o.result); };
    p.on(128, () => edit(null)); p.on(130, () => edit(L.current.data)); p.on(129, () => { const n = S.list.indexOf(L.current.data); S.list.splice(n, 1); S.dirty = true; draw(S.list[Math.min(n, S.list.length - 1)]); }); L.ondbl = r => edit(r.data); draw(S.list[0]); }
  const show = i => pages.forEach((p, n) => { p.el.hidden = n != i; }); box.strip.onselect = show; box.strip.select(a.tab || 0); ui.tab = q => box.strip.step(q);
  const adv = px(el("button", "abs", document.body, { type: "button" }), t.x, d.c[1].y, 75, 23); setText(el("span", "", adv), "Ad&vanced..."); adv.dataset.help = "Opens the full list of message rules for one account: rules at other times, more criteria and actions, and the filter log.";
  const save = () => { for (const k of ["mail", "news"]) if (state[k].dirty) { R.save(k, state[k].rules); state[k].dirty = false; } if (state.blocked.dirty) R.saveBlocked(state.blocked.list); };
  adv.addEventListener("click", () => { save(); const w2 = own(); close(); callAfter(w2, "MsgFilters", null, null); });
  d.on(1, () => { save(); close(); }); d.on(2, () => close()); focusFirst(pages[a.tab || 0].c[a.tab == 2 ? 131 : 128].el);
  if (a.create) setTimeout(() => state.mail.edit(null), 0);
}

export function edit(a) {
  const k = a.kind, r = a.rule, news = k == "news", list = { header: false, icons: false, checks: true, full: true }; cap.help = true;
  const p = dialog("o162", { title: `${a.isNew ? "New" : "Edit"} ${news ? "News" : "Mail"} Rule`, lists: { 129: list, 130: list }, ok: () => {
    r.name = p.get(132).trim(); if (!r.name) { msg("You must type in a name for this rule."); p.focus(132); return false; }
    if (!r.conds.length) { msg("You must select at least one criteria from the list to create a rule."); return false; } if (!r.acts.length) { msg("You must select at least one action from the list to create a rule."); return false; }
    for (const [q, l] of [["c", r.conds], ["a", r.acts]]) for (const i of l) if (!R.complete(i) && !value(r, q + ":" + i.k, k)) { D.show(r, link); return false; }
    const e = R.problem(r); if (e) { msg(e); D.show(r, link); return false; } a.result = r; } });
  const D = desc(p), link = id => { if (value(r, id, k)) D.show(r, link); }, order = (t, l) => l.sort((x, y) => t.findIndex(z => z[0] == x.k) - t.findIndex(z => z[0] == y.k));
  for (const [id, tab, key] of [[129, R.CONDS[k], "conds"], [130, R.ACTS[k], "acts"]]) {
    const L = p.c[id].list; L.items = tab.map(([c, t, no]) => ({ cells: [t], check: r[key].some(x => x.k == c), data: c, gray: !!no }));
    const flip = L.toggle.bind(L); L.toggle = x => { if (x.gray) return; flip(x); };
    L.oncheck = x => {
      const off = c => { r[key] = r[key].filter(y => y.k != c); const w = L.items.find(y => y.data == c); if (w?.check) flip(w); };
      if (!x.check) r[key] = r[key].filter(y => y.k != x.data); else if (!r[key].some(y => y.k == x.data)) { r[key].push({ k: x.data }); if (key == "conds") { if (x.data == "all") for (const y of L.items) y.data != "all" && y.check && off(y.data); else off("all"); if (x.data == "account") off("group"); if (x.data == "group") off("account"); } else if (x.data == "delete") for (const c of ["move"]) off(c); else if (x.data == "move") off("delete"); }
      order(tab, r[key]); if (r[key].some(y => y.k == x.data)) for (const y of L.items) y.check = r[key].some(z => z.k == y.data); D.show(r, link);
    };
  }
  p.set(132, r.name); D.show(r, link); focusFirst(p.c[129].el);
}

/** edits one value of a rule in place; true if it changed */
function value(r, id, kind) {
  if (id == "andor") { const o = child("rules-andor", { and: r.and }); if (o.result === undefined) return false; r.and = o.result; return true; }
  const [w, k] = id.split(":"), i = (w == "c" ? r.conds : r.acts).find(x => x.k == k); let o;
  if (["from", "to", "cc", "tocc", "subject", "body"].includes(k)) { o = child("rules-words", { k, v: [...(i.v || [])], not: i.not, all: i.all }); if (o.result) Object.assign(i, o.result); return !!o.result; }
  if (k == "move" || k == "copy") { const f = child("folders-choose", { title: k == "move" ? "Move" : "Copy", text: `${k == "move" ? "Move" : "Copy"} the item(s) to the selected folder:`, folder: i.v && MailServices.folderLookup.getFolderForURL(i.v), owner: own() }).result; if (!f) return false; if (f.isServer) { msg("Please select a folder."); return false; } i.v = f.URI; return true; }
  o = child("rules-value", { k, v: i.v, kind }); if (o.result === undefined) return false; i.v = o.result; return true;
}
export function andor(a) { const p = dialog("o167", { ok: () => { a.result = p.get(128); } }); p.set(a.and ? 128 : 129, true); focusFirst(p.c[a.and ? 128 : 129].input); }
const head = { from: "Where the From line", to: "Where the To line", cc: "Where the CC line", tocc: "Where the To or CC line", subject: "Where the Subject line", body: "Where the message body" };
const lines = o => [`${head[o.k]} ${o.not ? "does not contain" : "contains"}`, ...o.v.map((x, i) => (i ? (o.all ? "and " : "or ") : "") + `'${x}'`)];
export function words(a) {
  const pe = R.PEOPLE.has(a.k), p = dialog(pe ? "o82" : "o83", { ok: () => { if (p.get(128).trim()) add(); if (!a.v.length) { msg(pe ? "Type a name and click Add." : "Type a word and click Add."); return false; } a.result = { v: a.v, not: !!a.not, all: !!a.all }; } }), L = p.c[150].list;
  const draw = () => { L.items = lines(a).map((t, i) => ({ cells: [t], data: i - 1 })); up(); }, up = () => { p.enable(131, L.current?.data >= 0); p.enable(129, !!p.get(128).trim()); p.enable(132, a.v.length > 0); };
  const add = () => { for (const s of pe ? p.get(128).split(/;\s*/) : [p.get(128)]) { const v = s.trim(); if (v && !a.v.some(x => x.toLowerCase() == v.toLowerCase())) a.v.push(v); } p.set(128, ""); draw(); p.focus(128); };
  L.onselect = up; p.on(128, up); p.on(129, add); p.on(131, () => { a.v.splice(L.current.data, 1); draw(); }); p.on(132, () => { const o = child("rules-options", { k: a.k, v: a.v, not: a.not, all: a.all }); if (o.result) { Object.assign(a, o.result); draw(); } });
  p.c[128].el.addEventListener("keydown", ev => { if (ev.key == "Enter" && p.get(128).trim()) { ev.preventDefault(); ev.stopPropagation(); add(); } });
  if (pe) p.on(130, () => { const o = child("addr-pick", { title: "Select People", one: "&Rule Addresses:" }); for (const c of o.result?.to || []) if (c.email && !a.v.includes(c.email)) a.v.push(c.email); draw(); }); draw(); focusFirst(p.c[128].el);
}
export function options(a) {
  cap.help = false; const p = dialog(R.PEOPLE.has(a.k) ? "o84" : "o85", { ok: () => { a.result = { not: p.get(152), all: p.get(128) }; } }), up = () => { p.c[150].list.items = lines({ ...a, not: p.get(152), all: p.get(128) }).map(t => ({ cells: [t] })); };
  p.set(a.not ? 152 : 151, true).set(a.all ? 128 : 129, true); p.on([151, 152, 128, 129], up); up(); if (a.v.length < 2) p.enable([128, 129], false); focusFirst(p.c[a.not ? 152 : 151].input);
}
/** the small value dialogs: account, colour, size, age, priority, thread state, newsgroup, forward */
export { valueDialog as value };
function valueDialog(a) {
  const pick = (key, ids, vals) => { const p = dialog(key, { ok: () => { a.result = vals[ids.findIndex(i => p.get(i))]; } }); p.set(ids[Math.max(0, vals.indexOf(a.v))], true); focusFirst(p.c[ids[Math.max(0, vals.indexOf(a.v))]].input); return p; };
  const num = (key, max, def) => { const p = dialog(key, { ok: () => { const n = parseInt(p.get(128)); if (!(n > 0)) { msg("Please enter a number greater than zero."); p.focus(128); return false; } a.result = Math.min(n, max); } }); const s = p.c[129] || p.c[128].spin; if (s) Object.assign(s, { min: 1, max }); p.set(128, a.v || def); focusFirst(p.c[128].el); return p; };
  const combo = (key, list, o) => { const p = dialog(key, { ...o, ok: () => { a.result = p.get(128); } }); p.c[128].combo.list = list; if (a.v) p.set(128, a.v); focusFirst(p.c[128].el); return p; };
  switch (a.k) {
    case "account": return combo("o165", R.servers(a.kind).map(s => [s.rootFolder.URI, s.prettyName]), { text: a.kind == "news" ? { [-1]: undefined } : {} });
    case "group": return combo("o165", R.servers("news").flatMap(s => s.rootFolder.subFolders.map(f => [f.URI, f.name])), { title: "Select Newsgroup" }).anon.forEach((c, i) => { if (i == 0) setText(c.el, "Select a newsgroup:", true); if (i == 1) setText(c.el, "&Newsgroup:"); });
    case "color": { const p = combo("o166", Object.keys(R.COLORS).map(n => [n, n])); for (const m of p.c[128].combo.pop.children) { m.classList.add("menuitem-iconic"); m.style.setProperty("--sw", R.COLORS[m.getAttribute("value")]); } return p; }
    case "size": return num("o169", 4194303, 50); case "days": return num("o70", 9999, 5); case "priority": return pick("o73", radios("o73"), ["High", "Low"]); case "watch": return pick("o76", radios("o76"), ["watched", "ignored"]);
    case "forward": { const p = dialog("o170", { ok: () => { const l = p.get(128).split(/[;,]\s*/).map(s => s.trim()).filter(Boolean), bad = l.find(s => !/^[^\s@]+@[^\s@]+$/.test(MailServices.headerParser.parseEncodedHeader(s)[0]?.email || s)); if (!l.length || bad) { msg(bad ? `'${bad}' is not a complete e-mail address.` : "Type at least one e-mail address."); p.focus(128); return false; } a.result = l.map(s => MailServices.headerParser.parseEncodedHeader(s)[0]?.email || s); } });
      p.set(128, (a.v || []).join("; ")); p.on(129, () => { const o = child("addr-pick", { title: "Select People", one: "&Rule Addresses:" }); if (o.result) p.set(128, [p.get(128), ...o.result.to.map(c => c.email)].filter(Boolean).join("; ")); }); focusFirst(p.c[128].el); return p; }
  }
  throw new Error("no value dialog for " + a.k);
}
import { LAYOUT } from "chrome://paneless-oe/content/dialogs/layouts.mjs";
const radios = key => LAYOUT[key][3].filter(c => c[1] == "B" && [4, 9].includes(c[7] & 15)).map(c => c[0]);

export function apply(a) {
  const news = a.kind == "news", p = dialog("o206", { title: `Apply ${news ? "News" : "Mail"} Rules Now`, hide: [], lists: { 128: { header: false, icons: false, multi: true, full: true } } }), L = p.c[128].list, D = desc(p); let f = a.folder; cap.help = true;
  if (!f || (f.server.type == "nntp") != news || f.isServer) { const r = R.servers(a.kind)[0]?.rootFolder; f = news ? r?.subFolders[0] : r?.getFolderWithFlags(Ci.nsMsgFolderFlags.Inbox); }
  const down = L.down.bind(L); L.down = ev => { const r = ev.target.closest(".lvr"); if (r) { L.sel.has(r.row) ? L.sel.delete(r.row) : L.sel.add(r.row); L.focusRow = L.rows.indexOf(r.row); L.mark(); D.show(r.row.data); } }; const up = () => { p.enable(132, L.sel.size > 0 && !!f); p.set(133, f ? folderName(f) : ""); };
  L.items = a.rules.map(r => ({ cells: [r.name], data: r })); L.onselect = up; for (const r of L.items) if (r.data.enabled) L.sel.add(r); L.mark(); D.show(L.selected[0]?.data); up();
  p.on(135, () => { L.items.forEach(r => L.sel.add(r)); L.mark(); }); p.on(136, () => { L.sel.clear(); L.mark(); }); p.on(134, () => { const g = child("folders-choose", { title: "Apply To Folder", text: "Select the folder to apply the rules to:", folder: f, any: news, owner: own() }).result; if (g && !g.isServer) { f = g; up(); } });
  p.on(132, async () => {
    const fs = [f, ...(p.get(131) ? f.descendants : [])], busy = on => { document.documentElement.toggleAttribute("busy", on); p.enable([132, 2], !on); }; busy(true); let st = 0;
    try { st = await new Promise((res, rej) => { const t = setTimeout(() => res(-1), 60000), done = s => { clearTimeout(t); res(s); }; try { MailServices.filters.applyFiltersToFolders(R.tempList(f, L.selected.map(r => r.data), a.kind), fs, own().msgWindow, { QueryInterface: ChromeUtils.generateQI(["nsIMsgOperationListener"]), onStopOperation: done }); } catch (e) { rej(e); } }); } catch (e) { OE.log("apply rules: " + e); st = 1; }
    busy(false); up(); msg(st > 0 ? "One or more of your rules could not be applied." : `Your rule(s) have been applied to the folder ${folderName(f)}.`, st > 0 ? {} : { icon: "info" }); });
}
export function block(a) {
  const p = dialog("o205", { ok: () => { const s = p.get(128).trim().replace(/^.*<(.*)>$/, "$1").replace(/^@/, ""); if (!s || /\s/.test(s)) { msg("Type an e-mail address or a domain name."); p.focus(128); return false; } a.result = { a: s, mail: !p.get(130), news: !p.get(129) }; } });
  p.set(128, a.item.a).set(a.item.mail && a.item.news ? 131 : a.item.news ? 130 : 129, true); focusFirst(p.c[128].el);
}
/** Create Rule From Message / the plain New Mail Rule */
export function frommessage(a) { const r = fresh("mail", R.load("mail")); r.conds = [{ k: "from", v: [a.from], not: false, all: false }]; const o = { kind: "mail", rule: r, isNew: true }; Object.assign(a, o); edit(a); }
