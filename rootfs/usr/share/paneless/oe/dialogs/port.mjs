// File > Import > Messages (the "Outlook Express Import" wizard) and File > Export > Messages. The work is done in mbox.sys.mjs.
import { OE, LAYOUT, MailServices, Wizard, el, title, msg, ask, child, dialog, ui, close, guard, winPath, focusFirst } from "chrome://paneless-oe/content/dialogs/engine.mjs";
import { folderName, folderIcon } from "chrome://paneless-oe/content/dialogs/folders.mjs";
import { strip } from "chrome://paneless-oe/content/dialogs/engine.mjs";
const B = ChromeUtils.importESModule("chrome://paneless-oe/content/dialogs/mbox.sys.mjs");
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
    const c = p.$(1015).list.current?.data; if (!c) return false; if (!c[1]) return "other";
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
  others(W, a);
  return W.show(a.start || "program");
}

/* "Other programs and backups", and the menu commands for account settings: accounts, address books, appointments and messages of a Thunderbird or
 * SeaMonkey profile on this computer, in a folder or in a backup file. The work is done by Thunderbird's own importers. They change the settings
 * file, so the program has to start again before anything else is written to it: that is what Finish (or closing the window) does. */
LAYOUT.othersrc = ["Outlook Express Import", 317, 143, [[-1, "S", "&Select what to import from:", 21, 1, 226, 9, 1342308352], [1015, "L", "", 21, 11, 226, 76, 1352728835]]];
LAYOUT.otheritems = ["Outlook Express Import", 317, 143, [[-1, "S", "Select what to import from the following location:", 21, 1, 275, 8, 1342308352], [1003, "E", "", 21, 12, 226, 14, 1350633600], [1000, "B", "&Mail and news accounts, with their messages", 21, 34, 226, 10, 1342242819],
  [1001, "B", "Mess&ages only, to Local Folders", 21, 47, 226, 10, 1342242819], [1002, "B", "A&ddress books", 21, 60, 226, 10, 1342242819], [1004, "B", "A&ppointments and tasks", 21, 73, 226, 10, 1342242819], [-1, "S", "Outlook Express closes and opens again when the import is complete.", 21, 92, 275, 16, 1342308352]]];
const importer = n => new (ChromeUtils.importESModule(`resource:///modules/${n}.sys.mjs`)[n])();
async function sources() {
  const o = [];
  for (const [n, t] of [["ThunderbirdProfileImporter", "Mozilla Thunderbird"], ["SeamonkeyProfileImporter", "SeaMonkey"]]) {
    try { const I = importer(n); for (const s of await I.getSourceProfiles()) if (s.dir.exists() && I.validateSource(s.dir)) o.push({ name: s.name ? `${t} (${s.name})` : t, dir: s.dir, imp: I }); } catch (e) { OE.log("import, " + t + ": " + e); }
  }
  return [...o, { name: "Folder of Mozilla Thunderbird or SeaMonkey", pick: "dir" }, { name: "Backup file (*.zip)", pick: "zip" }];
}
async function pickZip() { const f = Cc["@mozilla.org/filepicker;1"].createInstance(Ci.nsIFilePicker); f.init(window.browsingContext, "Open", Ci.nsIFilePicker.modeOpen); f.appendFilter("Backup Files (*.zip)", "*.zip"); return (await new Promise(r => f.open(r))) == Ci.nsIFilePicker.returnOK ? f.file : null; }
function others(W, a) {
  let src = null;
  const p = W.add("other", "othersrc", "Select Source", { lists, focus: 1015, shown: async (p, back) => { if (back || L.rows.length) return; L.items = (await sources()).map(s => ({ cells: [s.name], data: s })); L.select(L.rows[0]); }, next: async () => {
    const c = L.current?.data; if (!c) return false; src = c;
    if (c.pick) {
      const f = await (c.pick == "zip" ? pickZip() : pickDir("Browse for Folder", home())); if (!f) return false;
      if (c.pick == "zip" && f.fileSize > 2147483647) { msg("The file is larger than 2 GB and cannot be read. Extract it to a folder first, and then import that folder."); return false; }
      if (f.equals(Services.dirsvc.get("ProfD", Ci.nsIFile))) { msg("Outlook Express is using this folder now. Please select another folder."); return false; }
      const I = importer("ThunderbirdProfileImporter"); W.busy(true); let ok; try { ok = I.validateSource(f); } finally { W.busy(false); }
      if (!ok) { msg(`No accounts or messages of Mozilla Thunderbird or SeaMonkey can be found in ${c.pick == "zip" ? "this file, or the file is damaged. Please select another file" : "this folder. Please select another folder"}.`); return false; }
      src = { dir: f, imp: I, zip: c.pick == "zip" };
    }
    return "otheritems";
  } }), L = p.$(1015).list; L.el.classList.add("std"); L.ondbl = () => guard(() => W.next());
  const q = W.add("otheritems", "otheritems", "Select What to Import", { focus: 1000, shown: (p, back) => { p.set(1003, winPath(src.dir.path)); if (!back && !q.seen) { q.seen = true; for (const i of [1000, 1002, 1004]) p.set(i, !a.accounts || i == 1000); } sync(); }, next: async () => {
    const items = { accounts: q.get(1000), mailMessages: q.get(1000) || q.get(1001), addressBooks: q.get(1002), calendars: q.get(1004) };
    if (!Object.values(items).some(Boolean)) { msg("Please select what you would like to import."); return false; }
    const r = child("port-run", { title: "Import", verb: "Importing", fixed: true, job: async o => {
      let d = src.dir, tmp = null; const from = src.zip ? 0.2 : 0; src.imp.onProgress = (n, of) => o.part(from + (1 - from) * n / of);
      if (src.zip) tmp = d = await src.imp.extractZipFile(d, x => o.part(x * 0.2));
      try { await src.imp.startImport(d, items); return { restart: true }; } finally { if (tmp) await IOUtils.remove(tmp.path, { recursive: true }).catch(() => {}); }
    } }), d = W.pages.done, bad = !r.result;
    d.ttl = bad ? "Import Not Complete" : "Import Complete"; if (bad) d.anon[0].el.textContent = "";
    d.text(3500, bad ? `The import could not be completed.${why(r.error) ? " " + why(r.error) : ""}` : "What you selected was successfully imported. Click Finish to close Outlook Express and open it again.", true);
    W.done = true; a.result = { restart: true }; return "done";                          // also after an error: part of the settings may have been written
  } });
  const sync = () => { q.enable(1001, !q.get(1000)); if (q.get(1000)) q.set(1001, false); }; q.on(1000, sync);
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

/* A calendar file (*.ics) opened from Explorer or a message: the pages of the import wizard, with Thunderbird's own calendar store behind them. Outlook
 * Express 5 has no calendar window, and the last page says so. Nothing in a calendar is changed or replaced: what is there already is left alone. */
LAYOUT.calitems = ["Outlook Express Import", 317, 143, [[-1, "S", "", 21, 1, 275, 16, 1342308352], [1000, "B", "&All appointments and tasks", 21, 24, 185, 10, 1342177289], [1001, "B", "&Selected appointments and tasks:", 21, 39, 199, 10, 1342177289], [1002, "SysListView32", "Folder List", 33, 51, 263, 91, 1350647817]]];
LAYOUT.calwhere = ["Outlook Express Import", 317, 143, [[-1, "S", "&Select the calendar to add them to:", 21, 1, 205, 9, 1342308352], [1015, "L", "", 21, 11, 226, 76, 1352728835]]];
const many = (n, what = "item") => `${n} ${what}${n == 1 ? "" : "s"}`;
/** the date and time as Explorer writes them; a whole day has no time */
function when(d) {
  if (!d) return ""; const day = `${d.month + 1}/${d.day}/${d.year}`; if (d.isDate) return day;
  const { cal } = ChromeUtils.importESModule("resource:///modules/calendar/calUtils.sys.mjs"), t = d.getInTimezone(cal.dtz.defaultTimezone);
  return `${t.month + 1}/${t.day}/${t.year} ${t.hour % 12 || 12}:${String(t.minute).padStart(2, "0")} ${t.hour < 12 ? "AM" : "PM"}`;
}
/** adds the items one by one: { count, old (were there already), bad } */
async function addItems(items, calendar, o) {
  const r = { count: 0, old: 0, bad: 0 }; let n = 0;
  // the calendar store waits until the main window is up; here there may be none
  if (!Services.wm.getMostRecentWindow("mail:3pane")) ChromeUtils.importESModule("resource:///modules/MailGlue.sys.mjs").MailGlue.resolveAfterStartUp?.();
  for (const it of items) {
    if (o.stop()) break; o.progress(calendar.name, ++n, items.length, 0, 1);
    try { if (await calendar.getItem(it.id)) r.old++; else { await calendar.addItem(it); r.count++; } } catch (e) { r.bad++; OE.log("calendar item: " + e); }
    if (n % 10 == 0) await new Promise(f => setTimeout(f));
  }
  return r;
}
export function calendar(a) {
  const { cal } = ChromeUtils.importESModule("resource:///modules/calendar/calUtils.sys.mjs"), { CalendarFileImporter } = ChromeUtils.importESModule("resource:///modules/CalendarFileImporter.sys.mjs");
  const W = new Wizard({ title: "Outlook Express Import", cancel: () => W.done || ask("The import has not been performed yet.\n\nAre you sure you want to exit the wizard?") }); W.head.querySelector(".wza").remove();
  window.addEventListener("close", ev => { if (!W.done) { ev.preventDefault(); ui.cancel(); } });
  for (const i of a.items) i.id ||= Services.uuid.generateUUID().toString().slice(1, 37);
  const own = a.name.replace(/\.ics$/i, "") || "Calendar"; let chosen = [];
  const p1 = W.add("items", "calitems", "Select Appointments and Tasks", { lists: { 1002: { multi: true, full: true, icons: false, sort: false, cols: [{ t: "Subject", w: 180 }, { t: "Date", w: 120 }, { t: "Location", w: 80 }] } }, next: () => {
    chosen = pick(); if (!chosen.length) { msg("Please select the appointments or tasks that you would like to import."); return false; } return "where";
  } });
  p1.anon[0].el.textContent = `The file '${a.name}' contains ${many(a.items.length, "appointment or task").replace("appointment or tasks", "appointments or tasks")}. Select what you would like to import into Outlook Express, and then click Next.`;
  p1.$(1002).list.items = a.items.map(i => ({ cells: [i.title || "(No subject)", when(i.startDate || i.entryDate || i.dueDate), i.getProperty("LOCATION") || ""], data: i }));
  const pick = choice(p1);
  const p2 = W.add("where", "calwhere", "Select Calendar", { lists, focus: 1015, next: () => {
    const c = L.current; if (!c) { msg("Please select a calendar."); return false; }
    let to = c.data; const fresh = !to;
    if (fresh) { to = cal.manager.createCalendar("storage", Services.io.newURI("moz-storage-calendar://")); to.name = own; cal.manager.registerCalendar(to); }
    const r = child("port-run", { title: "Import Calendar", verb: "Importing", unit: "Item", job: o => addItems(chosen, to, o) }), x = r.result || { count: 0, old: 0, bad: chosen.length }, d = W.pages.done;
    if (fresh && !x.count) cal.manager.removeCalendar(to);                                // nothing got into the calendar made a moment ago
    const t = [x.count || !x.old ? `${many(x.count)} ${x.count == 1 ? "was" : "were"} added to the calendar '${to.name}'.` : ""];
    if (x.old) t.push(`${many(x.old)} ${x.old == 1 ? "was" : "were"} already in the calendar '${to.name}' and ${x.old == 1 ? "was" : "were"} not changed.`);
    if (x.bad) t.push(`${many(x.bad)} could not be imported.`); if (r.stopped) t.unshift("The import was stopped.");
    const good = !x.bad && !r.stopped; d.ttl = !good ? "Import Not Complete" : x.count ? "Import Complete" : "Nothing Was Imported"; if (!good || !x.count) d.anon[0].el.textContent = "";
    d.text(3500, t.filter(Boolean).join(" "), true); d.text(3501, "Outlook Express has no calendar window. While it is running, it reminds you of appointments that have a reminder.", true);
    W.done = true; return "done";
  } });
  const L = p2.$(1015).list; L.el.classList.add("std"); L.items = [...new CalendarFileImporter().getTargetCalendars().map(c => ({ cells: [c.name], data: c })), { cells: [`New calendar '${own}'`], data: null }]; L.select(L.rows[0]); L.ondbl = () => guard(() => W.next());
  W.add("done", "o232", "Import Complete", { last: true, shown: () => { W.stack = []; W.enable("back", false); W.enable("cancel", false); }, next: () => true });
  return W.show("items");
}

/** "Importing 'Inbox'..." with the bar; Cancel stops after the message being read */
export function run(a) {
  const p = dialog("o221", { title: a.title }), bar = p.$(1012).el, w = Math.floor((p.$(1012).w - 2) / 12); bar.className = "pbar"; p.$(2).el.hidden = false;
  let stop = false; const cancel = () => { if (a.fixed) return; stop = a.stopped = true; p.enable(2, false); }; if (a.fixed) p.enable(2, false); ui.cancel = cancel; window.addEventListener("close", ev => { ev.preventDefault(); cancel(); }); p.text(2000, `${a.verb}...`, true);
  const blocks = n => { while (bar.children.length < Math.min(n, w)) el("i", "", bar); };
  a.job({ stop: () => stop, part: f => blocks(Math.round(f * w)), progress: (name, n, of, i, all) => { p.text(2000, `${a.verb} '${name}'...`, true); p.text(1014, n ? `${a.unit || "Message"} ${n}${of ? ` (of ${of})` : ""}` : "", true); blocks(Math.round((i + (of ? n / of : 0)) / all * w)); } })
    .then(r => { a.result = r; blocks(w); if (stop && r.count >= 0) a.stopped = true; }, e => { a.error = e; OE.log("port: " + e + "\n" + e.stack); }).finally(() => close());
}
