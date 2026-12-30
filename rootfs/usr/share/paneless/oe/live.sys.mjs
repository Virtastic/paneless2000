/* What Internet Explorer and Outlook Express have to know of Control Panel while they run. Loaded by ie5.sys.mjs and oe.sys.mjs.
 *   cue(name)      a switch of ~/.config/paneless/cues: "always" and "keyboard" (underlined letters and focus rectangles that are always there),
 *                  "snap" (the pointer goes to the default button); written by Display, Accessibility Options and Mouse Properties
 *   snap(win)      the pointer to the default button of a dialog that has just opened
 *   follow(...)    a colour scheme chosen while the program is open: its copies of our style sheets and pictures go over the originals now,
 *                  not at the next start. Never a script. */
const Cc = Components.classes, Ci = Components.interfaces;
const file = p => { const f = Cc["@mozilla.org/file/local;1"].createInstance(Ci.nsIFile); f.initWithPath(p); return f; };
const home = Services.dirsvc.get("Home", Ci.nsIFile).path;
const CONF = (Services.env.get("XDG_CONFIG_HOME") || home + "/.config") + "/paneless/", LOOK = (Services.env.get("XDG_DATA_HOME") || home + "/.local/share") + "/paneless/web-look/";

function read(path) {
  try {
    const f = file(path); if (!f.exists()) return "";
    const is = Cc["@mozilla.org/network/file-input-stream;1"].createInstance(Ci.nsIFileInputStream), s = Cc["@mozilla.org/scriptableinputstream;1"].createInstance(Ci.nsIScriptableInputStream);
    is.init(f, -1, 0, 0); s.init(is); const t = s.read(Math.min(s.available(), 65536)); s.close(); return t;
  } catch (e) { return ""; }
}

export const cue = name => new RegExp("^" + name + "=1$", "m").test(read(CONF + "cues"));
export const cuesAlways = () => /^(always|keyboard)=1$/m.test(read(CONF + "cues"));

const visible = e => e && !e.disabled && e.getClientRects().length > 0;
export function snap(win, tries = 0) {
  if (win.closed || tries > 20 || !tries && !cue("snap")) return;
  const doc = win.document, dlg = doc.querySelector("dialog"), f = doc.activeElement;
  let b = f?.localName == "button" ? f : null;
  if (!visible(b)) try { b = dlg?.getButton?.(dlg.defaultButton || "accept"); } catch (e) {}
  if (!visible(b)) b = [...doc.querySelectorAll("button.default, button[default=true]")].find(visible);
  if (doc.readyState != "complete" || Services.focus.activeWindow != win || !visible(b)) { win.setTimeout(snap, 50, win, tries + 1); return; }
  win.setTimeout(() => {                        // the window is in its place by then
    const r = b.getBoundingClientRect(), k = win.devicePixelRatio, u = win.windowUtils;
    try { u.sendNativeMouseEvent(Math.round((win.mozInnerScreenX + r.x + r.width / 2) * k), Math.round((win.mozInnerScreenY + r.y + r.height / 2) * k), u.NATIVE_MOUSE_MESSAGE_MOVE, 0, 0, null); } catch (e) {}
  }, 100);
}

/* ---- colour schemes */
function overrides(parts) {
  const out = [];
  for (const [part, pkg] of parts) {
    const walk = (dir, rel) => { for (const f of dir.directoryEntries) {
      if (f.isDirectory()) walk(f, rel + f.leafName + "/");
      else if (/^[\w@.-]+\.(css|svg|png)$/.test(f.leafName)) out.push(["override", "chrome://" + pkg + "/content/" + rel + f.leafName, Services.io.newFileURI(f).spec]);
    } };
    try { const root = file(LOOK + part); if (root.exists()) walk(root, ""); } catch (e) {}
  }
  return out;
}
/** The name of the copy in use (schemes/apply keeps each under a name of its own); "" = Windows Standard */
const which = () => { try { const f = file(LOOK.slice(0, -1)); return f.isSymlink() ? f.target : ""; } catch (e) { return ""; } };

/** Web pages: one that says nothing about its colours has the scheme's window colours ("Use Windows colors", Internet Options), its text boxes and
 *  lists too. The rules weigh nothing, so everything the page says wins, and what the user chose in Internet Options is a sheet of its own. The check
 *  boxes are drawn in the pages' processes (boxes.sys.mjs), which are told the colours. */
let paperSheet = null;
function paper(sss, where) {
  let c = null; try { c = JSON.parse(read(CONF + "color-scheme.json") || "{}").colors || null; } catch (e) {}
  if (c && !["Window", "WindowText", "ButtonFace", "ButtonHilight", "ButtonShadow", "ButtonDkShadow", "GrayText"].every(k => /^#[0-9a-f]{6}$/i.test(c[k]))) c = null;
  Services.ppmm.sharedData.set("paneless:colors", c); Services.ppmm.sharedData.flush();
  const old = paperSheet, two = `color: ${c?.WindowText}; background-color: ${c?.Window}; `;
  paperSheet = c && (c.Window.toLowerCase() != "#ffffff" || c.WindowText != "#000000") ? Services.io.newURI("data:text/css;charset=utf-8," + encodeURIComponent(
    `@namespace url("http://www.w3.org/1999/xhtml"); @media screen { @-moz-document ${where.map(p => `url-prefix("${p}:")`).join(", ")} { :where(html) { ${two}}
    :where(input:not([type="reset" i], [type="button" i], [type="submit" i], [type="checkbox" i], [type="radio" i], [type="range" i], [type="image" i], [type="file" i], [type="color" i], :disabled), textarea:not(:disabled), select:not(:disabled)) { ${two}} } }`)) : null;
  if (old) sss.unregisterSheet(old, sss.USER_SHEET); if (paperSheet) sss.loadAndRegisterSheet(paperSheet, sss.USER_SHEET);
}

/** The sheets that a document of ours names itself: read again */
function named(doc) {
  for (const n of [...doc.childNodes, ...doc.querySelectorAll("link[rel=stylesheet]")]) {
    if (n.nodeType == 7 && n.target == "xml-stylesheet" && /chrome:\/\/paneless-/.test(n.data)) n.replaceWith(doc.createProcessingInstruction(n.target, n.data));
    else if (n.localName == "link" && /paneless|^(?!\w+:)/.test(n.getAttribute("href"))) n.replaceWith(n.cloneNode());
  }
}

function* documents(win) {
  yield win.document;
  for (const f of win.document.querySelectorAll("browser, iframe")) { const d = f.contentDocument; if (d?.defaultView && /^(chrome|about):/.test(d.documentURI)) yield* documents(d.defaultView); }
}

/** manifest: a file beside our folder, only for its place; parts: [folder of the copy, package]...; sheets(uri): the sheets of a document;
 *  service: [[address, "AGENT_SHEET"]...] for the style sheet service; chrome: this program takes userChrome.css from the profile;
 *  pages: beginnings of the addresses of what it shows, web pages or messages */
export function follow({ manifest, parts, sheets, service = [], chrome = false, pages = null }) {
  let now = which(), held = null, own = null;
  const startup = Cc["@mozilla.org/addons/addon-manager-startup;1"].getService(Ci.amIAddonManagerStartup), sss = Cc["@mozilla.org/content/style-sheet-service;1"].getService(Ci.nsIStyleSheetService);
  if (pages) try { paper(sss, pages); } catch (e) {}
  const timer = Cc["@mozilla.org/timer;1"].createInstance(Ci.nsITimer), late = Cc["@mozilla.org/timer;1"].createInstance(Ci.nsITimer);
  const change = () => {
    const next = which(); if (next == now) return; now = next;
    if (pages) try { paper(sss, pages); } catch (e) {}
    // every sheet and picture of ours by name: the scheme's copy, or the original again (the start may have put another scheme's over it)
    const list = overrides(parts), have = new Set(list.map(o => o[1]));
    for (const [, pkg, base] of parts) if (base) {
      const walk = (dir, rel) => { for (const f of dir.directoryEntries) {
        const u = "chrome://" + pkg + "/content/" + rel + f.leafName;
        if (f.isDirectory()) walk(f, rel + f.leafName + "/"); else if (/\.(css|svg|png)$/.test(f.leafName) && !have.has(u)) list.push(["override", u, Services.io.newFileURI(f).spec]);
      } };
      try { walk(file(base), ""); } catch (e) {}
    }
    const old = held; held = startup.registerChrome(Services.io.newFileURI(file(manifest)), list); try { old?.destruct(); } catch (e) {}
    try { ChromeUtils.clearResourceCache({ chrome: true }); } catch (e) {}
    Services.obs.notifyObservers(null, "chrome-flush-caches");
    try { Cc["@mozilla.org/image/tools;1"].getService(Ci.imgITools).getImgCacheForDocument(null).clearCache(true); } catch (e) {}
    const again = () => { for (const [u, kind] of service) try { const uri = Services.io.newURI(u); if (sss.sheetRegistered(uri, sss[kind])) { sss.unregisterSheet(uri, sss[kind]); sss.loadAndRegisterSheet(uri, sss[kind]); } } catch (e) {} };
    again(); late.initWithCallback(again, 1500, Ci.nsITimer.TYPE_ONE_SHOT);       // pages: their processes hear of the new files a moment later
    const was = own;
    if (chrome) { const f = Services.dirsvc.get("UChrm", Ci.nsIFile).clone(); f.append("userChrome.css"); if (f.exists()) own = Services.io.newFileURI(f).spec + "?" + Date.now(); }
    for (const top of Services.wm.getEnumerator(null)) for (const doc of documents(top)) {
      const u = doc.defaultView.windowUtils;
      if (own && /^chrome:/.test(doc.documentURI)) { if (was) try { u.removeSheetUsingURIString(was, u.USER_SHEET); } catch (e) {} try { u.loadSheetUsingURIString(own, u.USER_SHEET); } catch (e) {} }
      if (/^chrome:\/\/paneless-/.test(doc.documentURI)) try { named(doc); } catch (e) {}
      for (const s of sheets(doc.documentURI)) { try { u.removeSheetUsingURIString(s, u.USER_SHEET); } catch (e) {} try { u.loadSheetUsingURIString(s, u.USER_SHEET); } catch (e) {} }
    }
  };
  // the scheme's program changes GTK's theme there and back, and this program hears of it
  const heard = { observe() { timer.initWithCallback(change, 700, Ci.nsITimer.TYPE_ONE_SHOT); } };
  Services.obs.addObserver(heard, "look-and-feel-changed");
  return { change, sheet: () => own, keep: [heard, timer, late] };        // whoever calls holds this
}
