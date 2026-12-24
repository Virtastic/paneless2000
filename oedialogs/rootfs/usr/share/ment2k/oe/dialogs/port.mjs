// File > Import > Messages (the "Outlook Express Import" wizard) and File > Export > Messages. The work is done in mbox.sys.mjs.
import { OE, MailServices, Wizard, el, title, msg, ask, child, dialog, ui, close, guard, winPath, focusFirst } from "chrome://ment2k-oe/content/dialogs/engine.mjs";
import { folderName, folderIcon } from "chrome://ment2k-oe/content/dialogs/folders.mjs";
import { strip } from "chrome://ment2k-oe/content/dialogs/engine.mjs";
const B = ChromeUtils.importESModule("chrome://ment2k-oe/content/dialogs/mbox.sys.mjs");
const lists = { 1002: { header: false, multi: true, cols: [{ t: "", w: 270 }] }, 1015: { header: false, icons: false, full: true } };
const pickDir = async (t, at) => { const f = Cc["@mozilla.org/filepicker;1"].createInstance(Ci.nsIFilePicker); f.init(window.browsingContext, t, Ci.nsIFilePicker.modeGetFolder); if (at?.exists()) f.displayDirectory = at; return (await new Promise(r => f.open(r))) == Ci.nsIFilePicker.returnOK ? f.file : null; };
const home = (...n) => { const f = Services.dirsvc.get("Home", Ci.nsIFile); for (const x of n) f.append(x); return f; };
const otherProfile = () => { const s = Cc["@mozilla.org/toolkit/profile-service;1"].getService(Ci.nsIToolkitProfileService), me = Services.dirsvc.get("ProfD", Ci.nsIFile); for (const p of s.profiles) { const m = p.rootDir.clone(); m.append("Mail"); if (!p.rootDir.equals(me) && m.exists()) return p.rootDir; } return null; };
const PROGRAMS = [["Eudora Pro or Light", () => null], ["Mozilla Thunderbird", otherProfile], ["Netscape Communicator Mail", () => (home("nsmail").exists() ? home("nsmail") : null)], ["Mail folder files (mbox) or saved messages (*.eml)", () => null], ["Other programs and backups", null]];
const why = e => ({ [Cr.NS_ERROR_FILE_READ_ONLY]: "Files cannot be saved in this folder. Please choose another folder.", [Cr.NS_ERROR_FILE_ACCESS_DENIED]: "Files cannot be saved in this folder. Please choose another folder.", [Cr.NS_ERROR_FILE_NO_DEVICE_SPACE]: "The disk is full." })[e?.result] || String(e?.message || e || "");
/** "All folders" / "Selected folders:" and the list below them */
function choice(p) {
  const L = p.$(1002).list, sync = () => p.enable(1002, p.get(1001)); p.set(1000, true); sync(); p.on([1000, 1001], sync);
  return () => (p.get(1000) ? L.rows : [...L.sel]).map(r => r.data);
}

export function main(a) {
  const W = new Wizard({ title: "Outlook Express Import", cancel: () => W.done || ask("The import has not been performed yet.\n\nAre you sure you want to exit the wizard?") }); W.head.querySelector(".wza").remove();   // the CD has no picture for this wizard
  window.addEventListener("close", ev => { if (!W.done) { ev.preventDefault(); ui.cancel(); } }); let prog = null, dir = null, pick;
  const first = W.add("program", "o225", "Select Program", { lists, focus: 1015, next: p => {
    const c = p.$(1015).list.current?.data; if (!c) return false; if (!c[1]) { a.result = "other"; return true; }
    if (prog != c) { prog = c; dir = c[1](); } return "where";
  } });
  const P = first.$(1015).list; P.el.classList.add("std"); P.items = PROGRAMS.map(c => ({ cells: [c[0]], data: c })); P.select(P.rows[0]); P.ondbl = () => guard(() => W.next());
  W.add("where", "o226", "Location of Messages", { shown: p => {
    p.set(1003, dir ? winPath(dir.path) : ""); if (!dir) p.anon[0].el.textContent = "The location of your e-mail messages could not be determined. Please select the location of the messages that you want to import.";
  }, focus: 1004, next: async p => {
    if (!dir) { msg("Select the location of the e-mail messages that you want to import."); return false; }
    W.busy(true); let r; try { r = await B.scan(dir); } finally { W.busy(false); }
    if (!r.folders.length) { msg(r.dbx ? "This folder holds messages of Outlook Express on Windows (*.dbx). Outlook Express on this computer cannot read these files.\n\nOn the other computer, drag the messages from Outlook Express to a folder. Each message becomes a file (*.eml). Then import that folder." : "No messages can be found in this folder or another application is running that has the required files open.\nPlease select another folder or try closing applications that may have files open."); return false; }
    const L = W.pages.folders.$(1002).list; L.items = r.folders.map(f => ({ cells: [f.path.join("\\")], icon: strip("fld16", 6), data: f })); return "folders";
  } }).on(1004, async () => { const d = await pickDir("Browse for Folder", dir); if (d) { dir = d; W.pages.where.set(1003, winPath(d.path)); } });
  pick = choice(W.add("folders", "o227", "Select Folders", { lists, next: () => {
    const l = pick(); if (!l.length) { msg("Please select the folder(s) that you would like to import."); return false; }
    const r = child("port-run", { title: "Import Messages", verb: "Importing", job: o => B.importAll(l, o) }), x = r.result || { count: 0, bad: ["?"] }, n = `${x.count} message${x.count == 1 ? "" : "s"}`;
    const bad = x.bad.length || r.stopped, d = W.pages.done; d.ttl = bad ? "Import Not Complete" : "Import Complete"; if (bad) d.anon[0].el.textContent = "";
    d.text(3500, r.stopped ? `The import was stopped. ${n} had been imported by then.` : bad ? `Not all of the messages from the folder '${x.bad[0]}' could be imported.${x.bad.length > 1 ? ` The same is true of ${x.bad.length - 1} more.` : ""} ${n} imported.` : `Your data from '${prog[0]}' was successfully imported into Outlook Express. ${n} imported, to Local Folders.`, true);
    W.done = true; a.result = x; return "done";
  } }));
  W.add("done", "o232", "Import Complete", { last: true, shown: () => { W.stack = []; W.enable("back", false); W.enable("cancel", false); }, next: () => true });
  return W.show("program");
}

export function out(a) {
  title("Export Messages"); const p = dialog("o220", { lists, ok: async () => {
    const l = pick(); if (!l.length) { msg("Please select the folder(s) that you would like to export."); return false; }
    const d = await pickDir("Browse for Folder", home()); if (!d) return false;
    const r = child("port-run", { title: "Export Messages", verb: "Exporting", job: o => B.exportAll(l, d, { ...o, name: folderName }) }), x = r.result;
    if (!x) { msg(`The message export has failed.\n\n${why(r.error)}`, { icon: "error" }); return false; }
    const n = `${x.count} message${x.count == 1 ? "" : "s"}`, at = winPath(x.dir.path);
    if (r.stopped) msg(`The export was stopped. ${n} had been exported by then, to:\n${at}`); else if (x.bad.length) msg(`Not all messages could be exported from: ${x.bad.join(", ")}.${x.error ? " " + why(x.error) : ""}\n\n${n} exported to:\n${at}`); else msg(`${n} exported to:\n${at}`, { icon: "info" });
    a.result = x; return true;
  } }), pick = choice(p), rows = [];
  const walk = (f, s) => { if (!f.isServer && B.exportable(f)) rows.push({ cells: [`${s.prettyName}\\${path(f)}`], icon: folderIcon(f), data: f }); for (const x of f.subFolders) walk(x, s); }, path = f => (f.parent.isServer ? "" : path(f.parent) + "\\") + folderName(f);
  for (const s of MailServices.accounts.allServers) if (["none", "imap", "pop3"].includes(s.type)) walk(s.rootFolder, s); p.$(1002).list.items = rows; focusFirst(p.$(1000).input);
}

/** "Importing 'Inbox'..." with the bar; Cancel stops after the message being read */
export function run(a) {
  const p = dialog("o221", { title: a.title }), bar = p.$(1012).el, w = Math.floor((p.$(1012).w - 2) / 12); bar.className = "pbar"; p.$(2).el.hidden = false;
  let stop = false; const cancel = () => { stop = a.stopped = true; p.enable(2, false); }; ui.cancel = cancel; window.addEventListener("close", ev => { ev.preventDefault(); cancel(); }); p.text(2000, `${a.verb}...`, true);
  const blocks = n => { while (bar.children.length < Math.min(n, w)) el("i", "", bar); };
  a.job({ stop: () => stop, progress: (name, n, of, i, all) => { p.text(2000, `${a.verb} '${name}'...`, true); p.text(1014, n ? `Message ${n}${of ? ` (of ${of})` : ""}` : "", true); blocks(Math.round((i + (of ? n / of : 0)) / all * w)); } })
    .then(r => { a.result = r; blocks(w); if (stop && r.count >= 0) a.stopped = true; }, e => { a.error = e; OE.log("port: " + e + "\n" + e.stack); }).finally(() => close());
}
