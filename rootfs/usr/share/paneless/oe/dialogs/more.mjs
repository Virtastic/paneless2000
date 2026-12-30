// Small dialogs of Outlook Express 5: About, View > Columns, View > Layout, Find Text in this Message.
import { OE, MailServices, Sheet, ListView, arg, dialog, cap, el, px, X, Y, msg, prefs, ui, focusFirst, close } from "chrome://paneless-oe/content/dialogs/engine.mjs";
const own = () => (arg.owner && !arg.owner.closed ? arg.owner : Services.wm.getMostRecentWindow("mail:3pane")), pane = () => own()?.document.getElementById("tabmail")?.currentAbout3Pane, SK = "chrome://paneless-oe/content/dialogs/art/";
const picture = (c, n, w, h) => { const i = el("img", "abs", c.el.parentNode, { src: SK + n + ".png", srcset: `${SK}${n}.png 1x, ${SK}${n}@2.png 2x`, alt: "" }); px(i, c.x, c.y, w, h); c.el.hidden = true; return i; };

export function about() {
  const p = dialog("o1", { lists: { 106: { cols: [{ t: "File", w: 190 }, { t: "Version", w: 130 }], icons: false, full: true } }, ok: () => true }); const c = p.c[101], a = picture(c, "about", 325, 117), w = picture(p.c[107], "about-win", 32, 32); for (const i of [a, w]) { i.style.width = i.style.height = "auto"; }
  const A = Services.appinfo; p.text(102, "5.00.3700.1000", true);
  // what really runs: names, versions and places of the programs behind the window
  const L = p.c[106].list, dir = Services.dirsvc.get("GreBinD", Ci.nsIFile).path; L.items = [["Thunderbird", A.version, dir], ["Gecko", A.platformVersion, dir], ["NSS (encryption)", Cc["@mozilla.org/security/nssversion;1"]?.getService(Ci.nsINSSVersion).NSS_Version || "", dir], ["Build", A.appBuildID, A.XPCOMABI]].filter(r => r[1]).map(x => ({ cells: x }));
}

/* ---------------------------------------------------------------- View > Columns */
const NAMES = { priorityCol: "Priority", attachmentCol: "Attachment", flaggedCol: "Flag", senderCol: "From", recipientCol: "To", subjectCol: "Subject", dateCol: "Received", receivedCol: "Arrived on server", sizeCol: "Size", accountCol: "Account", locationCol: "Folder", correspondentCol: "From / To", junkStatusCol: "Junk", unreadButtonColHeader: "Read", statusCol: "Status", tagsCol: "Color", unreadCol: "Unread in conversation", totalCol: "Messages in conversation", idCol: "Order received" };
export function columns(a) {
  const w = a.pane || pane(), tp = w.threadPane, p = dialog("o160", { lists: { 20000: { checks: true, header: false, icons: false } }, ok: () => {
    const l = L.rows.map(r => r.data); l.forEach((c, i) => { c.hidden = !L.rows[i].check; }); if (l.every(c => c.hidden)) { msg("At least one column must be visible."); return false; }
    const rest = tp.columns.filter(c => !(c.id in NAMES)), all = [...l, ...rest]; all.forEach((c, i) => { c.ordinal = i; });
    if (Object.keys(width).length) { const X = Services.xulStore, U = "chrome://messenger/content/messenger.xhtml", o = Object.fromEntries(X.getValue(U, "columns", "widths").split(",").filter(Boolean).map(s => s.split(":"))); X.setValue(U, "columns", "widths", Object.entries({ ...o, ...width }).map(e => e.join(":")).join(",")); }
    tp.onColumnsReordered({ columns: all }); a.result = true;
  } });
  const width = {}, L = p.c[20000].list, mk = () => tp.columns.filter(c => c.id in NAMES && !(c.isCustom)).map(c => ({ cells: [NAMES[c.id]], check: !c.hidden, data: c })), now = c => { const e = w.document.getElementById(c.id); return width[c.id] || Math.round(e?.getBoundingClientRect().width || 0) || +Services.xulStore.getValue("chrome://messenger/content/messenger.xhtml", "columns", "widths").match(new RegExp(c.id + ":(\\d+)"))?.[1] || 100; };
  const up = () => { const r = L.current, i = L.rows.indexOf(r); p.enable(20001, i > 0); p.enable(20002, i >= 0 && i < L.rows.length - 1); p.enable(20003, !!r && !r.check); p.enable(20004, !!r && r.check); p.enable(20006, !!r); if (r) p.set(20006, String(now(r.data))); };
  const go = d => { const i = L.rows.indexOf(L.current), l = [...L.rows], [r] = l.splice(i, 1); l.splice(i + d, 0, r); L.items = l; L.select(r); L.el.focus(); };
  L.items = mk(); L.onselect = up; L.oncheck = up; L.ondbl = r => { if (r) { L.toggle(r); up(); } }; L.select(L.rows[0]);
  p.on(20001, () => go(-1)).on(20002, () => go(1)).on(20003, () => { L.toggle(L.current); up(); }).on(20004, () => { L.toggle(L.current); up(); }).on(20006, () => { const n = parseInt(p.get(20006), 10); if (L.current && n >= 10 && n <= 2000) width[L.current.data.id] = n; });
  p.on(20005, () => { const { ThreadPaneColumns: T } = ChromeUtils.importESModule("chrome://messenger/content/ThreadPaneColumns.mjs"), d = T.getDefaultColumns(w.gFolder, w.gViewWrapper?.isSynthetic); for (const k in width) delete width[k]; L.items = d.filter(c => c.id in NAMES).map(c => ({ cells: [NAMES[c.id]], check: !c.hidden, data: tp.columns.find(x => x.id == c.id) || c })); L.select(L.rows[0]); });
  focusFirst(L.el);
}

/* ---------------------------------------------------------------- View > Layout: parts of the main window. Kept in paneless.oe.layout.*, applied by modules/65-more.sys.mjs */
export async function layout() {
  const w3 = pane(), B = (k, d = true) => prefs.getBoolPref(k, d), L = "paneless.oe.layout.";
  const page = { name: "Layout", key: "o152", art: { 3502: "oe-46-32", 3507: "oe-48-32" }, init(p) {
    p.set(120, B("paneless.oe.contacts")).set(103, B(L + "folderbar")).set(102, w3 ? w3.paneLayout.folderPaneVisible : true).set(116, B(L + "status")).set(118, B(L + "toolbar")); p.enable([119, 121, 117, 114], false); p.enable(102, !!w3);     // no Outlook Bar, Views Bar, Info Pane and toolbar editor here
    p.set(104, w3 ? w3.paneLayout.messagePaneVisible : true); const s = prefs.getIntPref("mail.pane_config.dynamic", 0) == 2; p.set(105, !s).set(106, s).set(107, B(L + "header")); const up = () => p.enable([105, 106, 107], p.get(104)); p.on(104, up); up(); p.enable(104, !!w3);
  }, apply(p) {
    OE.toggleContacts?.(own(), p.get(120)); prefs.setBoolPref("paneless.oe.contacts", p.get(120)); prefs.setBoolPref(L + "folderbar", p.get(103)); prefs.setBoolPref(L + "status", p.get(116)); prefs.setBoolPref(L + "toolbar", p.get(118)); prefs.setBoolPref(L + "header", p.get(107));
    if (w3) { w3.paneLayout.folderPaneVisible = p.get(102); w3.paneLayout.messagePaneVisible = p.get(104); } prefs.setIntPref("mail.pane_config.dynamic", p.get(106) ? 2 : 0); Services.obs.notifyObservers(null, "paneless-oe-layout");
  } };
  cap.help = true; const sh = new Sheet({ title: "Window Layout Properties", w: 237, h: 206, pages: [page] }); await sh.open(0);
}

/* ---------------------------------------------------------------- Edit > Find > Text in this Message */
export function text(a) {
  const f = a.browser.finder, p = dialog("c1540", { hide: [1038] }); let last = "", first = true; p.set(1057, true); const up = () => { const on = !!p.get(1152); p.enable(1, on); }; p.on(1152, () => { first = true; up(); }); p.set(1152, a.text || ""); up();
  const R = { onFindResult(d) { if (d.result == Ci.nsITypeAheadFind.FIND_NOTFOUND) msg("Finished searching the document.", { title: "Outlook Express", icon: "info" }); }, onCurrentSelection() {}, onHighlightFinished() {}, onMatchesCountResult() {} }; f.addResultListener(R); addEventListener("unload", () => { try { f.removeResultListener(R); f.removeSelection(); } catch (e) {} });
  const b = p.c[1].el.cloneNode(true); p.c[1].el.replaceWith(b); p.c[1].el = b; const go = () => { const t = p.get(1152); if (!t) return; f.caseSensitive = p.get(1041); f.entireWord = p.get(1040); const back = p.get(1056); if (first || t != last) { f.fastFind(t, false, false); if (back) f.findAgain(t, true, false, false); } else f.findAgain(t, back, false, false); first = false; last = t; };
  b.addEventListener("click", go); p.on([1040, 1041], () => { first = true; }); ui.ok = go; focusFirst(p.c[1152].input);
}
