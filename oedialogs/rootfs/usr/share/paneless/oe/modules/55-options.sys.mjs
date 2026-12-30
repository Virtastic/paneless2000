// The options of Outlook Express that Thunderbird has no preference for but that can be done honestly (oedialogs/, dialogs/options.mjs):
// paneless.oe.expandThreads, expandUnread, watchColor (about:3pane) and sendNow (compose window).
import { use, main, single } from "chrome://paneless-oe/content/dialogs/open.sys.mjs";
import { pushSigs } from "chrome://paneless-oe/content/dialogs/sigs.mjs";
const P = Services.prefs;
export function init(OE) {
  use(OE); (OE.accountAdded ||= []).push(() => pushSigs());            // the default signature reaches a new account too
  OE.registerCommand("tools.options", (win, a) => single(win, "options", a, w => main(w).openPreferencesTab?.()));
  const later = (w, fn, ms = 0) => w.setTimeout(() => { try { if (!w.closed) fn(); } catch (e) { OE.err("options", e); } }, ms);
  OE.onLoad("about:3pane", (w, doc) => {
    const color = () => { let s = doc.getElementById("oe-watch"); if (!s) { s = doc.createElementNS("http://www.w3.org/1999/xhtml", "style"); s.id = "oe-watch"; doc.head.append(s); } const c = P.getStringPref("paneless.oe.watchColor", ""); s.textContent = /^#[0-9A-F]{6}$/i.test(c) ? `#threadTree tr:not(.selected)[data-properties~="watch"] :is(td, .subject-line, span) { color: ${c} !important; }` : ""; };
    const threads = () => { if (P.getBoolPref("paneless.oe.expandThreads", false) && w.gViewWrapper?.showThreaded) later(w, () => w.goDoCommand("cmd_expandAllThreads"), 150); };
    // open the parents of folders with unread messages, once per change
    const unread = () => {
      if (!P.getBoolPref("paneless.oe.expandUnread", false) || !w.folderPane) return;
      for (const s of OE.S.MailServices.accounts.allServers) for (const f of s.rootFolder.descendants) {
        if (f.getNumUnread(false) <= 0 || f.getFlag(Ci.nsMsgFolderFlags.Junk) || f.getFlag(Ci.nsMsgFolderFlags.Trash)) continue;
        for (let q = f.parent; q; q = q.parent) { const r = w.folderPane.getRowForFolder(q); if (r?.classList.contains("collapsed")) w.folderTree.expandRow(r); }
      }
    };
    const obs = { observe(s, t) { if (t == "paneless-oe-options" || t == "nsPref:changed") { color(); later(w, unread); } } };
    const L = { onFolderIntPropertyChanged(f, p, a, b) { if (p == "TotalUnreadMessages" && b > a) later(w, unread, 200); } };
    color(); later(w, unread, 1500); w.addEventListener("folderURIChanged", threads);
    Services.obs.addObserver(obs, "paneless-oe-options"); OE.S.MailServices.mailSession.AddFolderListener(L, Ci.nsIFolderListener.intPropertyChanged);
    w.addEventListener("unload", () => { Services.obs.removeObserver(obs, "paneless-oe-options"); OE.S.MailServices.mailSession.RemoveFolderListener(L); }, { once: true });
  });
  // "Send messages immediately" off: Send puts the message into the Outbox, as in Outlook Express
  OE.onLoad("chrome://messenger/content/messengercompose/messengercompose.xhtml", w => {
    const now = w.SendMessage; if (typeof now != "function" || typeof w.SendMessageLater != "function") return;
    w.SendMessage = function () { return P.getBoolPref("paneless.oe.sendNow", true) ? now.apply(this, arguments) : w.SendMessageLater(); };
  });
}
