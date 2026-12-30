// Manage Identities, New Identity, Identity Properties, Switch Identities (templates and texts: msidntld.dll of Windows 2000).
import { OE, dialog, msg, ask, child, cap, ui, close, focusFirst, winPath } from "chrome://paneless-oe/content/dialogs/engine.mjs";
const I = ChromeUtils.importESModule("chrome://paneless-oe/content/dialogs/ident.sys.mjs");
const NOPASS = "An identity has no password of its own here: anyone who can use this computer with your Windows logon can open it. To protect the saved mail passwords, set a Primary Password: click Tools, Options, and then Advanced.";
const lists = { 1014: { header: false, icons: false, full: true } };
const failed = e => { OE.log("identities: " + e); msg("The list of identities could not be saved. Another copy of Outlook Express may have changed it.\nClose Outlook Express, start it again, and then try again.", { title: "Identities" }); };
const fill = (L, sel) => { L.el.classList.add("std"); L.items = I.list().map(p => ({ cells: [I.name(p)], data: p })); L.select(L.rows.find(r => r.data == sel) || L.rows[0]); };
/** the dialogs close first, then the main window switches */
const go = p => I.switchFrom(Services.wm.getMostRecentWindow("mail:3pane"), p);

/** New Identity and Identity Properties; a.profile = the identity to change. Result: the profile */
export function edit(a) {
  cap.help = true; const own = a.profile, p = dialog("m101", { title: own ? "Identity Properties" : "New Identity", art: { 650: "ident-52-32", 651: "ident-106-32" }, ok: async () => {
    const n = p.get(1008).trim(), bad = own && n == I.name(own) ? null : I.problem(n, own); if (bad) { msg(bad[0], { title: bad[1] }); p.focus(1008); return false; }
    try { if (own) await I.rename(own, n); else a.result = await I.create(n); a.result ||= own; } catch (e) { failed(e); return false; }
    if (a.offer && offer(a.result)) go(a.result); return true;
  } });
  if (!own) p.text(654, "Identity"); if (own) p.set(1008, I.name(own)); p.enable([1024, 1025], false); for (const k of [1024, 1025]) p.$(k).el.dataset.help = NOPASS;
  p.on(1029, () => msg("Each identity keeps its own accounts, messages, contacts and settings.\n\n" + NOPASS, { title: "Identities", icon: "info" })); focusFirst(p.$(1008).input);
}

/** after New: "Do you want to switch to John now?" */
const offer = p => OE.messageBox(window, { text: `Do you want to switch to ${I.name(p)} now?`, title: "Identity Added", buttons: ["&Yes", "&No"], def: 0 }) === 0;

export function main(a) {
  cap.help = true; const p = dialog("m107", { art: { 650: "ident-52-32" }, lists, ok: () => true }), L = p.$(1014).list, C = p.$(1011).combo, U = p.$(1013).combo;
  const start = () => { const v = I.list().map(x => [x.rootDir.path, I.name(x)]); C.list = v; U.list = v; C.value = U.value = (I.start() || I.current()).rootDir.path; };
  const up = () => { const x = L.current?.data; p.enable(1012, !!x && x != I.current()); p.enable(1005, !!x); };
  L.onselect = up; L.ondbl = () => p.$(1005).el.click(); fill(L, I.current()); start(); up(); ui.cancel = () => close();
  p.set(1032, true); p.enable([1032, 1013], false); p.$(1032).el.dataset.help = "Outlook Express always starts with the identity chosen here. To use another one, click File, and then Switch Identity."; p.$(1013).el.dataset.help = "Mail links in other programs open the identity that Outlook Express starts with.";
  C.on = async v => { try { await I.setStart(I.list().find(x => x.rootDir.path == v)); } catch (e) { failed(e); } start(); };
  p.on(1001, () => { const r = child("ident-edit", {}).result; if (!r) return; fill(L, r); start(); up(); if (offer(r)) { close(); a.leave?.(); go(r); } });
  p.on(1005, () => { const x = L.current.data; if (child("ident-edit", { profile: x }).result) { fill(L, x); start(); up(); } });
  p.on(1012, async () => {
    const x = L.current.data, n = I.name(x); if (I.busy(x)) { msg(`${n} is open in another window. Close that window first.`, { title: "Can't Delete Identity" }); return; }
    if (OE.messageBox(window, { text: `Are you sure you want to remove ${n} from the list of identities?\n\nIts accounts, messages and contacts are not erased. They stay on this computer in this folder:\n${winPath(x.rootDir.path)}`, title: "Warning", icon: "warning", buttons: ["&Delete", "Cancel"], def: 1 }) !== 0) return;
    try { await I.remove(x); } catch (e) { failed(e); } fill(L, I.current()); start(); up();
  });
  focusFirst(L.el);
}

/** File > Switch Identity */
export function choose() {
  cap.help = true; const p = dialog("m188", { title: "Switch Identities", art: { 650: "ident-52-32" }, lists, ok: () => { const x = L.current?.data; if (x && x != I.current()) go(x); return true; } }), L = p.$(1014).list;
  p.text(1021, `Current &identity: ${I.name(I.current()).replace(/&/g, "&&")}`); p.text(1034, "To switch identities, select the name below. To add or modify an identity, click Manage Identities.");
  p.enable([1023, 1004], false); p.$(1004).el.dataset.help = NOPASS; L.ondbl = () => p.$(1).el.click(); fill(L, I.current());
  p.on(1033, () => { if (ask("Are you sure you want to log off the current identity?", { title: "Log Off Current Identity" })) { const w = Services.wm.getMostRecentWindow("mail:3pane"); close(); I.leave(w); } });
  p.on(1028, () => { let gone = false; child("ident", { leave: () => { gone = true; } }); if (gone) close(); else fill(L, L.current?.data || I.current()); });
  focusFirst(L.el);
}
