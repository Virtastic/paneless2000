/* The Address Book, Find People and a business card (.vcf) without Outlook Express: in Windows 2000 they are a program of their own (wab.exe).
 *   thunderbird -addressbook          the Address Book window
 *   thunderbird -oe-people            the Find People box (Start > Search > For People)
 *   thunderbird -oe-vcard FILE        the card's property sheet with "Add to Address Book"
 *   thunderbird FILE.vcf              the same (Open With > Outlook Express)
 *   thunderbird FILE.ics              a calendar file: the import wizard (dialogs/port.mjs) alone, without the main window and its first-start wizard
 * Registered in front of Thunderbird's own handler, which opens its main window first. With the plain look (OE.plain) Thunderbird's answers. */
const D = "chrome://paneless-oe/content/dialogs/", CONTRACT = "@paneless/oe-wab-start;1", MAX = 1 << 20;
let OE;
/** a window without a parent; the argument reaches it as window.arguments[0], as with openDialog */
function open(file, arg, features) { arg.wrappedJSObject = arg; arg.onready = () => OE.markHealthy(); return Services.ww.openWindow(null, D + file, "_blank", "chrome,titlebar,close,centerscreen," + features, arg); }
const parent = () => Services.wm.getMostRecentWindow("mail:3pane");
function book() {
  const w = parent() || Services.wm.getMostRecentWindow("paneless:addressbook");
  if (w) { const b = OE.run("tools.addressbook", w); b?.focus(); return; }
  const [x, y] = Services.prefs.getStringPref("paneless.oe.ab.size", "590,430").split(",").map(Number);
  open("book.xhtml", { dlg: "addr", onfail: e => OE.log("Address Book: " + e) }, `dialog=no,resizable,minimizable,width=${x || 590},height=${y || 430}`);
}
let finder = null;
function people() {
  if (finder && !finder.closed) { finder.focus(); return; }
  finder = open("host.xhtml", { dlg: "addr-find", owner: parent(), onfail: e => OE.log("Find People: " + e) }, "dialog=yes,resizable=no");
}
/** one card after the other, as many as the file holds */
async function cards(path) {
  const say = text => OE.messageBox(parent(), { title: "Address Book", text, icon: "warning" });
  let list = [];
  try {
    const info = await IOUtils.stat(path); if (info.type != "regular" || info.size > MAX) throw new Error("not a card file");
    const text = new TextDecoder().decode(await IOUtils.read(path)).replace(/\r\n?/g, "\n");
    const { AddrBookCard } = ChromeUtils.importESModule("resource:///modules/AddrBookCard.sys.mjs");
    const { VCardProperties } = ChromeUtils.importESModule("resource:///modules/VCardUtils.sys.mjs");
    for (const m of text.match(/^BEGIN:VCARD$[\s\S]*?^END:VCARD\s*$/gim)?.slice(0, 100) || []) {
      const c = new AddrBookCard(), v = VCardProperties.fromVCard(m.replace(/\n/g, "\r\n"));
      c.setProperty("_vCard", v.toVCard()); list.push(c);
    }
  } catch (e) { OE.log("card file: " + e); list = []; }
  if (!list.length) return say("The Address Book could not open the file.\nIt is not a business card (vCard) file, or it is damaged.");
  for (const card of list) await new Promise(done => { const w = open("host.xhtml", { dlg: "addr-contact", card, vcard: true, owner: parent(), onfail: done }, "dialog=yes,resizable=no"); w.addEventListener("load", () => w.addEventListener("unload", () => done(), { once: true }), { once: true }); });
  return null;
}
/** a calendar file; every fault gets its own sentence, never a silent end */
async function calendarFile(path) {
  const name = PathUtils.filename(path), say = (text, icon = "warning") => { OE.messageBox(parent() && Services.wm.getMostRecentWindow(null), { title: "Outlook Express", text, icon }); return null; };
  let info; try { info = await IOUtils.stat(path); } catch (e) { return say(`The file '${name}' cannot be found.`); }
  if (info.type != "regular") return say(`The file '${name}' cannot be opened.`);
  if (!info.size) return say(`The file '${name}' is empty. There is nothing to import.`, "info");
  let items = [], text = "";
  try {
    text = new TextDecoder().decode(await IOUtils.read(path, { maxBytes: 65536 }));
    const { CalendarFileImporter } = ChromeUtils.importESModule("resource:///modules/CalendarFileImporter.sys.mjs"), F = Components.Constructor("@mozilla.org/file/local;1", "nsIFile", "initWithPath");
    items = await new CalendarFileImporter().parseIcsFile(new F(path));
  } catch (e) { OE.log("calendar file: " + e); if (e?.name == "NotAllowedError") return say(`The file '${name}' cannot be opened. You do not have permission to read it.`); }
  if (!items.length) return /BEGIN:VCALENDAR[\s\S]*END:VCALENDAR/i.test(text) && !/BEGIN:V(EVENT|TODO)/i.test(text) ? say(`The file '${name}' contains no appointments or tasks. There is nothing to import.`, "info") : say(`The file '${name}' cannot be imported.\nIt is not a calendar (iCalendar) file, or it is damaged.`);
  open("host.xhtml", { dlg: "port-calendar", items, name, owner: parent(), onfail: e => { OE.log("calendar import: " + e); say("The import wizard could not be started."); } }, "dialog=yes,resizable=no");
  return null;
}
/** the .ics or .vcf file on the command line, with -file or alone; taken off the line */
function fileArgument(cl) {
  let i = cl.findFlag("file", false), n = 2, a; if (i >= 0) a = i + 1 < cl.length ? cl.getArgument(i + 1) : ""; else { i = cl.length - 1; n = 1; a = i >= 0 ? cl.getArgument(i) : ""; if (i > 0 && cl.getArgument(i - 1).startsWith("-") && !/^--?(url|osint)$/.test(cl.getArgument(i - 1))) return null; }
  if (!/^(file:|(?![\w+.-]+:)).*\.(ics|vcf)$/i.test(a)) return null;
  const f = a.startsWith("file:") ? Services.io.newURI(a).QueryInterface(Ci.nsIFileURL).file : cl.resolveFile(a); cl.removeArguments(i, i + n - 1); return f;
}
class Start {
  QueryInterface = ChromeUtils.generateQI(["nsICommandLineHandler"]);
  helpInfo = "";
  handle(cl) {
    if (OE.plain) return;
    const one = (flag, fn) => { if (cl.handleFlag(flag, false)) { fn(); cl.preventDefault = true; } };
    try {
      const f = cl.handleFlagWithParam("oe-vcard", false), file = f === null ? fileArgument(cl) : f.startsWith("file:") ? Services.io.newURI(f).QueryInterface(Ci.nsIFileURL).file : cl.resolveFile(f);
      if (file) { cl.preventDefault = true; const job = /\.ics$/i.test(file.leafName) && f === null ? calendarFile : cards;
        Services.startup.enterLastWindowClosingSurvivalArea();       // no window yet while the file is read: stay
        job(file.path).catch(e => OE.err("file " + job.name, e)).finally(() => { Services.startup.exitLastWindowClosingSurvivalArea(); if (!Services.wm.getMostRecentWindow(null)) Services.startup.quit(Ci.nsIAppStartup.eAttemptQuit); });
        return; }
    } catch (e) { OE.err("card on the command line", e); }
    one("oe-people", people); one("addressbook", book);
  }
}
export function init(core) {
  OE = core;
  for (const f of ["book.xhtml", "host.xhtml"]) OE.onEarly(D + f, (win, doc) => { const a = win.arguments?.[0]?.wrappedJSObject || win.arguments?.[0]; if (/^addr/.test(a?.dlg)) doc.documentElement.setAttribute("icon", "oewab"); });
  OE.onEarly("chrome://paneless-oe/content/msgbox.xhtml", (win, doc) => { const a = win.arguments?.[0]?.wrappedJSObject || win.arguments?.[0]; if (a?.title == "Address Book") doc.documentElement.setAttribute("icon", "oewab"); else if (a?.title == "Outlook Express") doc.documentElement.setAttribute("icon", "oemain"); });
  const id = Components.ID("{6b0a3c1e-52a4-4a4e-9d2b-0f2c5c2a7e10}"), reg = Components.manager.QueryInterface(Ci.nsIComponentRegistrar), it = new Start();
  reg.registerFactory(id, "Windows Address Book start", CONTRACT, { createInstance: iid => it.QueryInterface(iid), QueryInterface: ChromeUtils.generateQI(["nsIFactory"]) });
  Services.catMan.addCategoryEntry("command-line-handler", "a-paneless-wab", CONTRACT, false, true);
}
