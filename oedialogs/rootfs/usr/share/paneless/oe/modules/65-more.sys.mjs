// Find Message, Text in this Message, View > Columns, View > Layout, About Outlook Express (oedialogs/, dialogs/find.* and more.mjs).
// Leave this module out and Thunderbird's own search window and About box open instead; Columns and Layout are then greyed.
import { use, main, modal, single, pane, folderOf } from "chrome://paneless-oe/content/dialogs/open.sys.mjs";
const D = "chrome://paneless-oe/content/dialogs/", MAIN = "chrome://messenger/content/messenger.xhtml", L = "paneless.oe.layout.";
export function init(OE) {
  use(OE); const S = OE.S.Services, accounts = () => OE.S.MailServices.accounts.accounts.length > 0;
  const find = (win, a) => {
    const [w, h] = S.prefs.getStringPref("paneless.oe.find.size", "0,0").split(",").map(Number), f = a?.folder === undefined ? (pane(win)?.oeRoot ? null : folderOf(win)) : a.folder, m = main(win);
    return m.openDialog(D + "find.xhtml", "_blank", `chrome,titlebar,dialog=no,resizable,close,minimizable,centerscreen,width=${Math.max(w, 565)},height=274`, { dlg: "find", owner: m, folder: f, onfail: e => { OE.log("fallback for Find Message: " + e); m.searchAllMessages?.(f); } });
  };
  OE.registerCommand("find.message", find, accounts); OE.registerCommand("find.infolder", find, accounts);
  const msgBrowser = win => { const m = win.gMessage ? win : win.messageBrowser?.contentWindow || pane(win)?.messageBrowser?.contentWindow || win.document.getElementById("tabmail")?.currentAboutMessage; return m?.gMessage ? m.getMessagePaneBrowser?.() : null; };
  OE.registerCommand("find.text", (win, a) => { const b = a?.browser?.finder ? a.browser : msgBrowser(win); if (b) single(win, "more-text", { browser: b }, () => b.ownerGlobal.document.getElementById("FindToolbar")?.onFindCommand?.()); }, win => !!msgBrowser(win));
  OE.registerCommand("help.about", win => modal(win, "more-about", {}, () => main(win).openAboutDialog?.()));
  OE.registerCommand("view.columns", (win, a) => modal(win, "more-columns", { pane: a?.about3Pane || pane(win), owner: main(win) }), win => { const p = pane(win); return !!p?.gFolder && !p.oeRoot && !p.gFolder.isServer && !!p.gViewWrapper; });
  OE.registerCommand("view.layout", win => modal(win, "more-layout", { owner: main(win) }), win => !!pane(win));
  // parts of the main window that View > Layout hides
  OE.sheet(MAIN, D + "layout.css"); OE.sheet("about:3pane", D + "layout.css");
  const set = (doc, keys) => { for (const k of keys) doc.documentElement.toggleAttribute("oe-no-" + k, !S.prefs.getBoolPref(L + k, true)); }, watch = (win, doc, keys) => { const f = { observe: () => { set(doc, keys); win.OEupdate?.(); } }; set(doc, keys); S.obs.addObserver(f, "paneless-oe-layout"); win.addEventListener("unload", () => S.obs.removeObserver(f, "paneless-oe-layout"), { once: true }); };
  OE.onDocument(MAIN, (win, doc) => watch(win, doc, ["toolbar", "folderbar", "status"]));
  OE.onDocument("about:message", (win, doc) => watch(win, doc, ["header"])); OE.sheet("about:message", D + "layout.css");
}
