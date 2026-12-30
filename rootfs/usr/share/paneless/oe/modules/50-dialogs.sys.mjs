// PANELESS Outlook Express dialogs (oedialogs/): registers the dialog commands of SHARED.md. If a dialog cannot be built or
// fails, Thunderbird's own dialog for the same job opens instead.
import { use, main, single } from "chrome://paneless-oe/content/dialogs/open.sys.mjs";
let OE;
const tb = {
  account: type => win => { const w = main(win); type == "news" ? w.openDialog("chrome://messenger/content/AccountWizard.xhtml", "AccountWizard", "chrome,modal,titlebar,centerscreen") : (w.oeAccountHub || w.openAccountHub)?.call(w, "MAIL"); },
  settings: win => main(win).MsgAccountManager?.(null),
};

/** Thunderbird's own sign-in window, framed as an Internet Explorer window: same page, same address, same padlock state */
const SIGNIN = "chrome://messenger/content/browserRequest.xhtml";
function signin(win, doc) {
  if (!win.arguments?.[0]?.wrappedJSObject) return;                  // also used by add-on pop-ups: leave those alone
  const h = doc.getElementById("header"), f = doc.getElementById("headerMessage"), lock = doc.getElementById("security-icon"), b = doc.getElementById("requestFrame");
  if (!h || !f || !lock || !b) return;
  doc.documentElement.setAttribute("ie5", "1");
  const el = (c, t) => { const e = doc.createElementNS("http://www.w3.org/1999/xhtml", "div"); e.className = c; if (t) e.textContent = t; return e; };
  const field = el("ie-field"); h.append(el("ie-label", "Address"), field); field.append(f);
  const bar = el("ie-status"), text = el("ie-text"), pane = el("ie-pane"), zone = el("ie-zone", "Internet"), say = el("", "Opening page..."); text.append(say); say.style.cssText = "border:0";
  pane.append(lock); bar.append(text, el("ie-pane"), pane, zone); b.after(bar);
  const L = { QueryInterface: ChromeUtils.generateQI(["nsIWebProgressListener", "nsISupportsWeakReference"]), onProgressChange() {}, onContentBlockingEvent() {}, onSecurityChange() {},
    onLocationChange(p) { if (p.isTopLevel) win.setTimeout(() => { f.scrollLeft = 0; f.setSelectionRange?.(0, 0); }, 0); },
    onStatusChange(p, r, s, m) { say.textContent = m; },
    onStateChange(p, r, fl) { if (p.isTopLevel && fl & Ci.nsIWebProgressListener.STATE_STOP && fl & Ci.nsIWebProgressListener.STATE_IS_WINDOW) say.textContent = "Done"; } };
  const title = () => { doc.title = (b.contentTitle || "Sign in") + " - Microsoft Internet Explorer"; };
  win.addEventListener("load", () => win.setTimeout(() => { try { b.addProgressListener(L, Ci.nsIWebProgress.NOTIFY_ALL); win.oeSigninListener = L; title(); } catch (e) { OE.err("signin", e); } }, 0));
  b.addEventListener("pagetitlechanged", title);
}

export function init(core) {
  OE = core; use(core); OE.accountAdded ||= [];   // functions(nsIMsgAccount) other pieces run for an account the wizard made
  OE.sheet(SIGNIN, "chrome://paneless-oe/content/dialogs/signin.css");
  OE.onDocument(SIGNIN, signin);
  OE.registerCommand("account.new", (win, a = {}) => single(win, "icw", { type: a?.type || "mail", ...a }, tb.account(a?.type)));
  OE.registerCommand("tools.accounts", (win, a) => single(win, "accounts", a, tb.settings));
  // Every way to a new account opens the Internet Connection Wizard. Thunderbird's own menus, account settings, start page and
  // first start all end in openAccountHub() of the main window; the original stays as the fallback (tb.account above).
  const MAIN = "chrome://messenger/content/messenger.xhtml", wizard = (win, type) => OE.run("account.new", win, { type });
  const route = win => {
    if (win.oeAccountHub || typeof win.openAccountHub != "function") return; win.oeAccountHub = win.openAccountHub; win.oeAccountSetup = win.openAccountSetup; win.oeNewsWizard = win.openNewsgroupAccountWizard;
    win.openAccountHub = async type => (type == "ADDRESS_BOOK" ? win.oeAccountHub(type) : wizard(win, "mail")); win.openAccountSetup = type => wizard(win, type == "NEWS" ? "news" : "mail"); win.openNewsgroupAccountWizard = () => wizard(win, "news");
  };
  OE.onDocument(MAIN, route); OE.onLoad(MAIN, route);
  OE.onPlain?.(() => { for (const w of OE.S.Services.wm.getEnumerator("mail:3pane")) if (w.oeAccountHub) { w.openAccountHub = w.oeAccountHub; w.openAccountSetup = w.oeAccountSetup; w.openNewsgroupAccountWizard = w.oeNewsWizard; delete w.oeAccountHub; } });
  const A = () => OE.S.MailServices.accounts, none = () => !A().accounts.some(a => a.incomingServer && !["none", "im", "rss"].includes(a.incomingServer.type));
  let greeted = false;                                                // first start without an account, as Outlook Express 5
  OE.onLoad(MAIN, win => { if (greeted) return; greeted = true; win.setTimeout(() => { if (none() && !OE.S.Services.prefs.getBoolPref("paneless.oe.noFirstWizard", false)) wizard(win, "mail"); }, 1500); });
  OE.needAccount = win => { if (A().allIdentities.length) return true; wizard(win, "mail"); return false; };   // New Mail, Reply, Send and Receive
}
