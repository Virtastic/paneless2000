/* Paneless 2000 Outlook Express: no way leads to one of Thunderbird's modern pages.
 * - every tab passes tabmail.openTab(): Address Book, Options, Find and message windows open instead of a tab; Calendar, Tasks and Chat do not exist in
 *   Outlook Express 5; settings pages open in a window of their own (win/page.xhtml), dressed by skin/tbpage.css
 * - the sub-dialogs of those pages are real windows (gSubDialog), dressed by skin/tbdialog.css
 * - the program calls itself Outlook Express (l10n/), except on licence pages
 * Nothing here answers, hides or shortens a security question. If the skin gives up (OE.plain), everything is Thunderbird's own again. */
const MAIN = "chrome://messenger/content/messenger.xhtml";
const PAGES = /^(about:(preferences|accountsettings|addons|support|import|policies|config|license|rights|buildconfig|certificate|profiles|downloads|processes|telemetry|networking|memory)|chrome:\/\/messenger\/content\/(AccountManager|am-[\w-]+|preferences\/preferences|aboutImport|about-support\/aboutSupport)\.xhtml)(?=[?#]|$)/;
let OE;
const mainWin = () => Services.wm.getMostRecentWindow("mail:3pane");
const stack = re => { for (let f = Components.stack; f; f = f.caller) if (re.test(f.name || "")) return true; return false; };

/** a page of settings in a window of its own; returns something that looks like a tab to Thunderbird's code */
function openPage(win, url, args = {}) {
  if (!PAGES.test(url)) throw new Error("not a settings page: " + url);                // the page is loaded with system rights: only the addresses listed above
  const key = url.replace(/[?#].*/, "");
  for (const w of Services.wm.getEnumerator("paneless-oe:page")) if (w.oePage?.key == key) { w.oePage.again(url, args); w.focus(); return w.oePage.tab; }
  const tab = { browser: {}, panel: null, mode: { name: "contentTab", type: "contentTab" }, title: "", oePage: true };
  win.openDialog(OE.BASE + "win/page.xhtml", "_blank", "chrome,titlebar,dialog=yes,resizable,centerscreen,width=" + (/accountsettings/.test(url) ? 820 : 700) + ",height=" + (/accountsettings/.test(url) ? 560 : 520), { url, key, args, tab, OE });
  return tab;
}
/** a certificate in a window of its own, in front of the dialog that asked (certViewer.xhtml no longer exists in Thunderbird) */
function showCertificate(win, cert) {
  const url = "about:certificate?cert=" + encodeURIComponent(cert.getBase64DERString());
  win.openDialog(OE.BASE + "win/page.xhtml", "_blank", "chrome,titlebar,dialog=yes,modal,resizable,centerscreen,width=560,height=440", { url, key: url, args: {}, tab: { browser: {}, mode: {} }, OE });
}
const external = url => Cc["@mozilla.org/uriloader/external-protocol-service;1"].getService(Ci.nsIExternalProtocolService).loadURI(Services.io.newURI(url));

function openTab(tm, win, real, mode, args = {}) {
  const none = { browser: {}, panel: null, mode: { name: mode, type: mode }, title: "" };
  if (stack(/^(restoreTab|_?restoreTabs|undoCloseTab)$/)) return mode == "mail3PaneTab" && !tm.tabInfo.length ? real(mode, args) : null;      // tabs left open by an older version
  switch (mode) {
    case "mail3PaneTab": if (!tm.tabInfo.length) return real(mode, args);
      if (args.folderURI) { tm.switchToTab(0); tm.currentAbout3Pane?.displayFolder(args.folderURI); return tm.tabInfo[0]; }
      return real(mode, args);                                                       // a found conversation: list of messages, no other way to show it
    case "mailMessageTab": { const h = OE.S.MailServices.messageServiceFromURI(args.messageURI).messageURIToMsgHdr(args.messageURI); OE.S.MailUtils.openMessageInNewWindow(h, args.viewWrapper); return none; }
    case "addressBookTab": OE.run("tools.addressbook", win); return none;
    case "preferencesTab": return openPage(win, "about:preferences", { ...args, prefs: true });
    case "glodaFacet": case "glodaSearch": OE.run("find.message", win); return none;
    case "calendar": case "tasks": case "calendarEvent": case "calendarTask": case "chat": OE.log("no such page in Outlook Express: " + mode); return none;
    case "contentTab": {
      const url = String(args.url || args.contentPage || "");
      if (/^https?:/.test(url)) { external(url); return none; }
      if (/^about:account(hub|setup|provisioner)/.test(url)) { OE.run("account.new", win, { type: "mail" }); return none; }
      if (/^about:preferences/.test(url)) return openPage(win, url, { ...args, prefs: true });
      if (!PAGES.test(url)) return real(mode, args);                                   // file:, data:, moz-extension:, unknown about: ... stay Thunderbird's own business
      return openPage(win, url, args);
    }
  }
  return real(mode, args);
}

function guard(win, doc) {
  const tm = doc.getElementById("tabmail"); if (!tm || Object.hasOwn(tm, "openTab")) return;
  tm.openTab = function (mode, args) {
    const real = (m, a) => Object.getPrototypeOf(tm).openTab.call(tm, m, a);
    if (OE.plain) return real(mode, args);
    try { return openTab(tm, win, real, mode, args); } catch (e) { OE.err("openTab " + mode, e); return real(mode, args); }
  };
  const swap = (name, fn) => { const old = win[name]; if (typeof old != "function") return; win[name] = function (...a) { if (OE.plain) return old.apply(this, a); return fn(...a); }; };
  swap("openAboutDialog", () => OE.run("help.about", win));
  swap("openAddonsMgr", async view => { const t = openPage(win, "about:addons", { view }); return t.browser.contentWindow; });
  swap("toOpenWindowByType", (type, uri, f) => { for (const w of Services.wm.getEnumerator(type)) { w.focus(); return; } win.openDialog(uri, "_blank", f || "chrome,extrachrome,menubar,resizable,scrollbars,status,toolbar"); });
  // "Add an address book" of the Account Hub: Outlook Express does this with Tools > Accounts > Add > Directory Service
  const hub = win.openAccountHub; if (typeof hub == "function") win.openAccountHub = type => (type == "ADDRESS_BOOK" && !OE.plain ? OE.run("account.new", win, { type: "ldap" }) : hub.call(win, type));
  // developer tools: not a part of Outlook Express, and nothing in the menus leads there
  for (const id of ["key_errorConsole", "key_devtoolsToolbox"]) doc.getElementById(id)?.setAttribute("disabled", "true");
  OE.onPlain(() => { delete tm.openTab; for (const id of ["key_errorConsole", "key_devtoolsToolbox"]) doc.getElementById(id)?.removeAttribute("disabled"); });
}

/** Sub-dialogs of the settings pages (fonts, connection, saved passwords, certificates...) as windows. Same pages, same arguments, same call-backs. */
function subDialogs(win) {
  const stub = { _overlay: win.document.createElement("div"), _closeButton: { remove() {} }, _removeDialogEventListeners() {}, resizeDialog() {}, resizeVertically() { const w = this.win; w?.setTimeout(() => { const more = w.document.documentElement.scrollHeight - w.innerHeight; if (more > 0) w.resizeBy(0, Math.min(more, 300)); }, 60); }, close() { list.at(-1)?.win?.close(); } };
  const list = [];
  const open = (url, { features = "", closingCallback, closedCallback, allowDuplicateDialogs } = {}, ...params) => {
    if (!allowDuplicateDialogs && list.some(d => d._openedURL == url)) return undefined;
    const d = { ...stub, _openedURL: url }; let button = "cancel", done = false;
    const end = () => { if (done) return; done = true; list.splice(list.indexOf(d), 1); for (const f of [closingCallback, closedCallback]) try { f?.(new win.CustomEvent("dialogclosing", { detail: { button } })); } catch (e) { OE.err("sub-dialog " + url, e); } };
    list.push(d);
    const root = win.browsingContext.topChromeWindow, w = root.openDialog(url, "_blank", "chrome,titlebar,dialog=yes,centerscreen,dependent," + (/resizable=no/.test(features) ? "resizable=no" : "resizable"), ...params);
    d.win = d._frame = w; d.closed = d._closedPromise = new Promise(r => { d.resolve = r; });
    // the page behind waits, as behind every Windows dialog
    root.oePage?.block(w);
    const hook = () => {
      try { w.opener = win; } catch (e) {}
      w.gSubDialog = { _topDialog: d, _dialogs: [d], open };
      w.document.addEventListener("dialogaccept", () => { button = "accept"; }); w.document.addEventListener("dialogcancel", () => { button = "cancel"; });
    };
    const poll = win.setInterval(() => { if (w.closed) { win.clearInterval(poll); root.oePage?.unblock(w); end(); d.resolve(); } }, 60);
    w.addEventListener("DOMContentLoaded", hook, { once: true });
    return d;
  };
  Object.defineProperty(win, "gSubDialog", { configurable: true, writable: true, value: { open, _dialogs: list, dialogs: list, get _topDialog() { return list.at(-1); }, get hasDialogs() { return list.length > 0; }, close: () => list.at(-1)?.win.close(), abortDialogs() { for (const d of [...list]) d.win.close(); }, focusTopDialog: () => list.at(-1)?.win.focus() } });
}

/** Sizes: Thunderbird lays these out for the middle of a page and leaves them cramped or far too wide as windows. [width] = height by content. */
const SIZES = { connection: [430], resetpassword: [420], setp12password: [430], changepassword: [400], abCardDAVDialog: [430], changemp: [400], removemp: [380], messengerLanguages: [440], fonts: [500], receipts: [430], offline: [330], notifications: [300], certManager: [600, 400], device_manager: [600, 360], cookies: [470, 470], passwordManager: [600, 400],
  permissions: [470, 330], "am-identities-list": [430, 260], "am-server-advanced": [430, 300], "am-identity-edit": [560, 520], removeAccount: [430], SmtpServerEdit: [430, 340], keyWizard: [560, 440], keyDetailsDlg: [600, 460], FilterEditor: [560, 460], history: [440, 340], attachmentReminder: [400, 330], applicationManager: [440, 330], FilterListDialog: [520, 420], feedSubscriptions: [560, 460], "feed-subscriptions": [560, 460], subscribe: [520, 430], activity: [430, 330],
  exceptionDialog: [430], downloadcert: [420], clientauthask: [440], editcacert: [420], enigmailKeyManager: [760, 420] };
const SIZED = new RegExp("^chrome://[\\w-]+/content/(.*/)?(" + Object.keys(SIZES).join("|") + ")\\.xhtml");
function fit(win, doc) {
  if (win.browsingContext.topChromeWindow != win || win.oeFitted) return; win.oeFitted = true;
  const [w, h] = SIZES[SIZED.exec(doc.documentURI)[2]], root = doc.documentElement;
  const go = () => { if (win.closed) return; if (h) { win.resizeTo(w + win.outerWidth - win.innerWidth, h + win.outerHeight - win.innerHeight); win.setTimeout(() => { let low = 0; for (const b of doc.querySelectorAll("button, dialog")) low = Math.max(low, (b.localName == "dialog" ? b.shadowRoot?.querySelector(".dialog-button-box")?.getBoundingClientRect() : b.getBoundingClientRect())?.bottom || 0);
    const more = Math.max(root.scrollHeight, low ? low + 10 : 0) - win.innerHeight, wide = root.scrollWidth - win.innerWidth; if (!win.closed && (more > 0 || wide > 0)) win.resizeBy(Math.max(0, Math.min(wide, 240)), Math.max(0, Math.min(more, 160))); }, 60); } else { root.style.setProperty("width", w + "px", "important"); root.style.setProperty("min-width", "0", "important"); for (const c of doc.querySelectorAll("dialog, window > vbox")) { c.style.setProperty("width", w + "px", "important"); c.style.setProperty("min-width", "0", "important"); c.style.setProperty("box-sizing", "border-box", "important"); } win.sizeToContent(); } };
  go(); win.setTimeout(go, 120); 
  if (!h) win.setTimeout(() => { if (!win.closed) { win.resizeBy(0, 1); win.resizeBy(0, -1); } }, 260);
}

export function init(core) {
  OE = core; OE.openPage = openPage; OE.isPage = url => PAGES.test(url); OE.showCertificate = showCertificate;
  try {                                                                                  // the name in translated texts and in old-style string files
    L10nRegistry.getInstance().registerSources([new L10nFileSource("paneless-oe", "app", ["en-US"], OE.BASE + "l10n/{locale}/")]);
  } catch (e) { OE.err("name", e); }
  OE.onDocument(MAIN, guard); OE.onLoad(MAIN, guard);
  OE.sheet(PAGES, "tbpage.css");
  OE.onLoad(SIZED, fit);
  OE.onLoad(/openpgp\/content\/ui\/keyWizard\.xhtml/, (win, doc) => { if (!doc.title) doc.title = "Add a Personal OpenPGP Key"; });
  // our picture in the title bar and the taskbar of windows that would show Thunderbird's
  OE.onEarly(/^chrome:\/\/(messenger|messenger-newsblog|openpgp|pippki|mozapps|calendar|global)\/content\/(?!messenger\.|messengercompose\/messengercompose|messageWindow|hiddenWindow).*\.xhtml/, win => { const r = win.document.documentElement; if (r && win.browsingContext.topChromeWindow == win) r.setAttribute("icon", "oemain"); });
  OE.onLoad(/^about:(preferences|accountsettings)/, win => { if (win.browsingContext.topChromeWindow?.oePage) subDialogs(win); });
}
