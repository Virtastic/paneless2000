/* The Address Book, Find People and a business card (.vcf) without Outlook Express: in Windows 2000 they are a program of their own (wab.exe).
 *   thunderbird -addressbook          the Address Book window
 *   thunderbird -oe-people            the Find People box (Start > Search > For People)
 *   thunderbird -oe-vcard FILE        the card's property sheet with "Add to Address Book"
 * Registered in front of Thunderbird's own handler, which opens its main window first. With the plain look (OE.plain) Thunderbird's answers. */
const D = "chrome://ment2k-oe/content/dialogs/", CONTRACT = "@ment2k/oe-wab-start;1", MAX = 1 << 20;
let OE;
/** a window without a parent; the argument reaches it as window.arguments[0], as with openDialog */
function open(file, arg, features) { arg.wrappedJSObject = arg; arg.onready = () => OE.markHealthy(); return Services.ww.openWindow(null, D + file, "_blank", "chrome,titlebar,close,centerscreen," + features, arg); }
const parent = () => Services.wm.getMostRecentWindow("mail:3pane");
function book() {
  const w = parent() || Services.wm.getMostRecentWindow("ment2k:addressbook");
  if (w) { const b = OE.run("tools.addressbook", w); b?.focus(); return; }
  const [x, y] = Services.prefs.getStringPref("ment2k.oe.ab.size", "590,430").split(",").map(Number);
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
class Start {
  QueryInterface = ChromeUtils.generateQI(["nsICommandLineHandler"]);
  helpInfo = "";
  handle(cl) {
    if (OE.plain) return;
    const one = (flag, fn) => { if (cl.handleFlag(flag, false)) { fn(); cl.preventDefault = true; } };
    try {
      const f = cl.handleFlagWithParam("oe-vcard", false);
      if (f !== null) { const file = f.startsWith("file:") ? Services.io.newURI(f).QueryInterface(Ci.nsIFileURL).file : cl.resolveFile(f); cl.preventDefault = true;
        Services.startup.enterLastWindowClosingSurvivalArea();       // no window yet while the file is read: stay
        cards(file.path).catch(e => OE.err("card", e)).finally(() => { Services.startup.exitLastWindowClosingSurvivalArea(); if (!Services.wm.getMostRecentWindow(null)) Services.startup.quit(Ci.nsIAppStartup.eAttemptQuit); });
        return; }
    } catch (e) { OE.err("card on the command line", e); }
    one("oe-people", people); one("addressbook", book);
  }
}
export function init(core) {
  OE = core;
  for (const f of ["book.xhtml", "host.xhtml"]) OE.onEarly(D + f, (win, doc) => { const a = win.arguments?.[0]?.wrappedJSObject || win.arguments?.[0]; if (/^addr/.test(a?.dlg)) doc.documentElement.setAttribute("icon", "oewab"); });
  OE.onEarly("chrome://ment2k-oe/content/msgbox.xhtml", (win, doc) => { const a = win.arguments?.[0]?.wrappedJSObject || win.arguments?.[0]; if (a?.title == "Address Book") doc.documentElement.setAttribute("icon", "oewab"); });
  const id = Components.ID("{6b0a3c1e-52a4-4a4e-9d2b-0f2c5c2a7e10}"), reg = Components.manager.QueryInterface(Ci.nsIComponentRegistrar), it = new Start();
  reg.registerFactory(id, "Windows Address Book start", CONTRACT, { createInstance: iid => it.QueryInterface(iid), QueryInterface: ChromeUtils.generateQI(["nsIFactory"]) });
  Services.catMan.addCategoryEntry("command-line-handler", "a-ment2k-wab", CONTRACT, false, true);
}
