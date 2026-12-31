/* PANELESS Outlook Express core. Loaded by paneless.cfg as chrome://paneless-oe/content/oe.sys.mjs.
 * - loads every modules/*.sys.mjs (each exports init(OE)); a module that throws is skipped
 * - style sheets per document (OE.sheet), code per document (OE.onDocument / OE.onLoad)
 * - command registry for menus, toolbars and dialogs (OE.registerCommand / OE.run)
 * - Windows 2000 message box and dialogs
 * - self-check: if a window lacks what the skin needs, everything goes back to Thunderbird's plain look
 * See oexpress/SHARED.md for the contract with the dialogs. */

const { XPCOMUtils } = ChromeUtils.importESModule("resource://gre/modules/XPCOMUtils.sys.mjs");
const S = { Services };
XPCOMUtils.defineLazy(S, {
  MailServices: "resource:///modules/MailServices.sys.mjs",
  MailUtils: "resource:///modules/MailUtils.sys.mjs",
  MailE10SUtils: "resource:///modules/MailE10SUtils.sys.mjs",
  FileUtils: "resource://gre/modules/FileUtils.sys.mjs",
});

const BASE = "chrome://paneless-oe/content/";
const earlyHooks = [], docHooks = [], loadHooks = [], sheets = [], plainHooks = [], checks = [];
const commands = new Map();
let log = () => {}, share = "", healthy = false, ended = false;
let LIVE, look;        // live.sys.mjs: switches and colour schemes of Control Panel while this program runs
let chromeHandle;      // keeps chrome://paneless-oe/ registered (see paneless.cfg)

const matches = (rule, uri) => (rule instanceof RegExp ? rule.test(uri) : uri === rule || uri.startsWith(rule + "?") || uri.startsWith(rule + "#"));

export const OE = {
  S,
  BASE,
  plain: false,
  log(m) { log(m); },
  err(where, e) { log("ERROR " + where + ": " + e + "\n" + (e?.stack || "")); },

  // ---- commands
  /** fn(win, arg); enabled(win) -> bool; o: {checked(win) -> bool, label(win) -> "&Text", hidden(win) -> bool} */
  registerCommand(id, fn, enabled, o) { commands.set(id, { fn, enabled, ...o }); },
  /** checked/label/hidden of a command now, undefined if it has none */
  state(id, what, win) {
    try { return commands.get(id)?.[what]?.(win); } catch (e) { return undefined; }
  },
  has(id) { return commands.has(id); },
  /** Keep a command under a second name before replacing it. */
  alias(name, id) { commands.set(name, commands.get(id)); },
  /** Run a command. Falls back to nothing (returns undefined) if it is unknown or fails. */
  run(id, win, arg) {
    const c = commands.get(id);
    if (!c) { log("no command " + id); return undefined; }
    try { return c.fn(win, arg); } catch (e) { OE.err("command " + id, e); return undefined; }
  },
  /** Whether a command that can be switched on is on now. */
  checked(id, win) { try { return !!commands.get(id)?.checked?.(win); } catch (e) { return false; } },
  /** Whether a command can run now: false if it is unknown or its `enabled` test says no. */
  enabled(id, win) {
    const c = commands.get(id);
    if (!c) return false;
    if (!c.enabled) return true;
    try { return !!c.enabled(win); } catch (e) { return false; }
  },

  // ---- documents
  onEarly(uri, fn) { earlyHooks.push({ uri, fn }); },         // the root element exists, nothing else
  onDocument(uri, fn) { docHooks.push({ uri, fn }); },       // DOM ready, before Thunderbird's load handlers finish
  onLoad(uri, fn) { loadHooks.push({ uri, fn }); },           // after the window's load event
  sheet(uri, file) { sheets.push({ uri, url: file.includes(":") ? file : BASE + "skin/" + file }); },
  onPlain(fn) { plainHooks.push(fn); },                       // undo what a module did to open windows
  /** After `delay` ms, `test(win, doc)` must return "" (healthy) or a reason. A reason switches to the plain look. */
  check(uri, test, delay = 3000) { checks.push({ uri, test, delay }); },

  // ---- helpers
  el(doc, tag, attrs, ...kids) {
    const e = tag.startsWith("xul:") ? doc.createXULElement(tag.slice(4)) : doc.createElementNS("http://www.w3.org/1999/xhtml", tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (typeof v == "function") e.addEventListener(k.replace(/^on/, ""), v);
      else if (v === true) e.setAttribute(k, "true");
      else if (v !== false && v !== null && v !== undefined) e.setAttribute(k, v);
    }
    for (const k of kids.flat()) if (k !== null && k !== undefined) e.append(k);
    return e;
  },
  /** "&File" -> {label: "File", key: "F"} ("&&" is a real ampersand). */
  amp(text) {
    let key = "";
    const label = text.replace(/&(.)/g, (m, c) => { if (c != "&" && !key) key = c; return c; });
    return { label, key };
  },
  get folderNames() { return { inbox: "Inbox", queue: "Outbox", sent: "Sent Items", trash: "Deleted Items", drafts: "Drafts" }; },

  // ---- dialogs
  openDialog(win, file, arg, o = {}) {
    const url = file.includes(":") ? file : BASE + "dialogs/" + file;
    const f = ["chrome", "titlebar", "dialog=yes", "centerscreen", "resizable=" + (o.resizable ? "yes" : "no")];
    if (o.modal !== false) f.push("modal=yes"); else f.push("dependent=yes");
    return win.openDialog(url, o.name || "_blank", f.join(","), arg);
  },
  /** Windows 2000 message box. Returns the index of the button, -1 if closed. Falls back to Thunderbird's prompt. */
  messageBox(win, o) {
    const buttons = o.buttons || ["OK"];
    const a = { text: o.text, title: o.title || "Outlook Express", icon: o.icon || "", buttons, def: o.def || 0, check: o.check, checked: false, result: -1 };
    try {
      (win || Services.ww).openDialog
        ? win.openDialog(BASE + "msgbox.xhtml", "_blank", "chrome,titlebar,dialog=yes,modal=yes,centerscreen,resizable=no", a)
        : Services.ww.openWindow(null, BASE + "msgbox.xhtml", "_blank", "chrome,titlebar,dialog=yes,modal=yes,centerscreen,resizable=no", { wrappedJSObject: a });
    } catch (e) {
      OE.err("messageBox", e);
      a.result = Services.prompt.confirmEx(win, a.title, a.text, buttons.map((b, i) => (Ci.nsIPrompt.BUTTON_TITLE_IS_STRING * [1, 256, 65536][i])).reduce((x, y) => x + y, 0),
        ...[0, 1, 2].map(i => (buttons[i] ? OE.amp(buttons[i]).label : null)), null, {});
    }
    o.checked = a.checked;
    return a.result;
  },

  /** One line of text: v = {title, text, value}; v.result is set when OK is chosen. */
  input(win, v) { win.openDialog(BASE + "win/input.xhtml", "_blank", "chrome,titlebar,dialog=yes,modal=yes,centerscreen,resizable=no", v); return v.result; },

  /** Give up on the skin: undo it in open windows. The next start tries once more; after a second failure without a healthy start in between
   * paneless.cfg keeps the plain look for a day or ten starts, then ours is tried again (preferences "paneless.oe.guard.*", explained there). */
  goPlain(reason) {
    if (OE.plain) return;
    OE.plain = true;
    log("PLAIN LOOK: " + reason);
    Services.console.logStringMessage("paneless: Outlook Express look switched off: " + reason);
    try {
      Services.prefs.setIntPref(GUARD + "strikes", Services.prefs.getIntPref(GUARD + "strikes", 0) + 1); Services.prefs.setIntPref(GUARD + "since", Math.floor(Date.now() / 1000));
      forget("open", "cut", "rest");
      Services.prefs.setStringPref("paneless.oe.plainReason", String(reason).slice(0, 300));
      Services.prefs.savePrefFile(null);
    } catch (e) {}
    for (const w of Services.wm.getEnumerator(null)) {
      try { forEachDoc(w, d => { removeSheets(d); d.documentElement.removeAttribute("paneless-oe"); }); } catch (e) {}
    }
    for (const fn of plainHooks) { try { fn(); } catch (e) { OE.err("undo", e); } }
  },

  start(o) {
    ({ share, log, handle: chromeHandle } = o);
    // closed before the self-check was done: this start says nothing, so it is taken back. Strikes stay. (SIGTERM ends Thunderbird without this notice.)
    for (const t of ["quit-application-granted", "quit-application"]) Services.obs.addObserver(() => endedInOrder(), t);
    try {
      LIVE = ChromeUtils.importESModule(BASE + "live.sys.mjs");
      look = LIVE.follow({ manifest: share + "/chrome.manifest", parts: [["oe", "paneless-oe", share]], pages: ["imap", "mailbox", "news", "news-message", "imap-message", "mailbox-message", "file"], sheets: uri => (OE.plain ? [] : [...sheetsFor(uri)]), service: [[BASE + "skin/scrollbars.css", "AGENT_SHEET"]] });
    } catch (e) { OE.err("Control Panel", e); }
    for (const name of moduleFiles()) {
      try {
        const m = ChromeUtils.importESModule(BASE + "modules/" + name);
        m.init?.(OE);
        log("module " + name);
      } catch (e) { OE.err("module " + name, e); }
    }
    Services.obs.addObserver(doc => { try { early(doc); } catch (e) {} }, "document-element-inserted");
    Services.obs.addObserver(doc => { try { ready(doc); } catch (e) { OE.err("document", e); } }, "chrome-document-interactive");
  },
  /** Called by the main window module once its self-check passed. */
  markHealthy() { markHealthy(); },
  get share() { return share; },
  /** Display > Effects or Accessibility Options: letters and focus rectangles are there all the time */
  cuesAlways() { try { return !!LIVE?.cuesAlways(); } catch (e) { return false; } },
};

const GUARD = "paneless.oe.guard.", forget = (...l) => { for (const k of l) Services.prefs.clearUserPref(GUARD + k); };
function endedInOrder() {
  if (healthy || ended || OE.plain) return;
  ended = true; const n = Services.prefs.getIntPref(GUARD + "open", 0) - 1;
  if (n > 0) Services.prefs.setIntPref(GUARD + "open", n); else forget("open");
  Services.prefs.savePrefFile(null);
}
function markHealthy() {
  if (healthy || OE.plain) return;
  healthy = true;
  forget("open", "cut", "session", "began", "strikes", "since", "rest");
  Services.prefs.savePrefFile(null);
}

function moduleFiles() {
  const dir = new S.FileUtils.File(share + "/modules");
  const names = [];
  if (dir.exists()) for (const f of dir.directoryEntries) if (/\.sys\.mjs$/.test(f.leafName)) names.push(f.leafName);
  return names.sort();
}

function* sheetsFor(uri) { for (const s of sheets) if (matches(s.uri, uri)) yield s.url; }

function early(doc) {
  if (OE.plain || !doc?.defaultView) return;
  const uri = doc.documentURI || "";
  if (!/^(chrome|about):/.test(uri)) return;
  const u = doc.defaultView.windowUtils;
  for (const s of sheetsFor(uri)) u.loadSheetUsingURIString(s, u.USER_SHEET);
  for (const h of earlyHooks) if (matches(h.uri, uri)) { try { h.fn(doc.defaultView, doc); } catch (e) { OE.err("early " + uri, e); } }
}
function removeSheets(doc) {
  const u = doc.defaultView.windowUtils;
  for (const s of sheetsFor(doc.documentURI)) { try { u.removeSheetUsingURIString(s, u.USER_SHEET); } catch (e) {} }
}
function forEachDoc(win, fn) {
  fn(win.document);
  for (const f of win.document.querySelectorAll("browser, iframe")) {
    const d = f.contentDocument;
    if (d?.defaultView && /^(chrome|about):/.test(d.documentURI)) forEachDoc(d.defaultView, fn);
  }
}

/** Dialogs: underlined letters stay hidden until Alt is pressed, unless the dialog was opened with the keyboard (as in Windows 2000). */
function keyCues(win, root) {
  let from = null;
  try { from = win.opener?.document?.documentElement; } catch (e) {}
  if (from?.hasAttribute("oe-keys") || LIVE?.cuesAlways()) root.setAttribute("oe-keys", "");
  win.addEventListener("keydown", e => { if (e.key == "Alt" || e.key == "F10") root.setAttribute("oe-keys", ""); }, true);
}

function ready(doc) {
  if (OE.plain || !doc?.location) return;
  const uri = doc.documentURI, win = doc.defaultView;
  const call = (h, where) => { if (!OE.plain) { try { h.fn(win, doc); } catch (e) { OE.err(where + " " + uri, e); } } };
  if (doc.documentElement.classList.contains("w2k")) keyCues(win, doc.documentElement);
  if (/^chrome:/.test(uri) && win.opener && win.browsingContext.topChromeWindow == win) win.addEventListener("load", () => LIVE?.snap(win), { once: true });
  // the main window's check is part of a module (10-main); if that module is the broken one, nobody would ask
  if (matches("chrome://messenger/content/messenger.xhtml", uri)) win.addEventListener("load", () => win.setTimeout(() => { if (!healthy) OE.goPlain("main window: no self-check after a minute"); }, 60000), { once: true });
  for (const h of docHooks) if (matches(h.uri, uri)) call(h, "document");
  const late = loadHooks.filter(h => matches(h.uri, uri)), chk = checks.filter(c => matches(c.uri, uri));
  if (!late.length && !chk.length) return;
  const onload = () => {
    for (const h of late) call(h, "load");
    // On a busy machine a window can need long to finish: ask again for 40 seconds before calling it broken.
    const ask = (c, n) => win.setTimeout(() => {
      if (OE.plain || win.closed) return;
      let bad;
      try { bad = c.test(win, doc); } catch (e) { bad = String(e); }
      if (!bad) return;
      if (n < 10) { log("not ready: " + bad); ask(c, n + 1); } else OE.goPlain(uri.replace(/.*\//, "") + ": " + bad);
    }, n ? 4000 : c.delay);
    for (const c of chk) ask(c, 0);
  };
  if (doc.readyState == "complete") onload(); else win.addEventListener("load", onload, { once: true });
}
