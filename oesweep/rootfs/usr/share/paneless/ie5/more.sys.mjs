/* Commands and switches of Internet Explorer 5 that Firefox has no window for: Text Size, Send, Edit, script errors, friendly addresses, unused folders.
 * The switches are the ones of Internet Options > Advanced (paneless.cfg, section 4). */
const PR = Services.prefs, BASE = "chrome://paneless-ie5/content/", TITLE = "Microsoft Internet Explorer";
const err = (t, e) => Services.console.logStringMessage("paneless-ie5: " + t + ": " + e + "\n" + (e?.stack || ""));
const file = p => { const f = Cc["@mozilla.org/file/local;1"].createInstance(Ci.nsIFile); f.initWithPath(p); return f; };
const windows = () => [...Services.wm.getEnumerator("navigator:browser")];
const D = PR.getDefaultBranch("");
D.setIntPref("paneless.ie.text_size", 2); D.setBoolPref("paneless.ie.close_folders", true); D.setBoolPref("paneless.ie.no_script_debug", true); D.setBoolPref("paneless.ie.script_errors", false);
D.setBoolPref("paneless.ie.friendly_urls", false); D.setStringPref("paneless.ie.html_editor", ""); D.setBoolPref("paneless.ie.addressbar", true);

/* ---- Text Size: one setting for every page and window, kept for the next start, as in IE 5. Firefox puts its own text size back to 1 with every
 * page it opens; ours goes on top of that, and its own zoom (Ctrl and +) still works beside it. */
export const SIZES = [0.7, 0.85, 1, 1.25, 1.5];          // Smallest ... Largest
export const textSize = n => n === undefined ? PR.getIntPref("paneless.ie.text_size", 2) : PR.setIntPref("paneless.ie.text_size", n);
const wanted = b => /^(https?|file|ftp|data|blob)$/.test(b.currentURI?.scheme || "") && !b.isSyntheticDocument ? SIZES[textSize()] || 1 : 1;
function sizes(win) {
  const Z = win.ZoomManager; if (!Z || Z.paneless) return; Z.paneless = true; const set = Z.setZoomForBrowser;
  Z.setZoomForBrowser = function (b, v) { set.call(this, b, v); if (this.useFullZoomForBrowser ? this.useFullZoomForBrowser(b) : this.useFullZoom) b.textZoom = wanted(b); };
  const all = () => { for (const b of win.gBrowser.browsers) try { const v = wanted(b); if (Math.abs(b.textZoom - v) > 0.001) b.textZoom = v; } catch (e) { err("text size", e); } };
  const p = { onLocationChange: () => { all(); win.setTimeout(all, 0); }, QueryInterface: ChromeUtils.generateQI(["nsIWebProgressListener", "nsISupportsWeakReference"]) }, o = { observe: all };
  win.gBrowser.addProgressListener(p); PR.addObserver("paneless.ie.text_size", o); win.addEventListener("unload", () => PR.removeObserver("paneless.ie.text_size", o), { once: true }); win.panelessSizes = p; all();
}

/* ---- the page as a file */
function folder(what) {                                  // private, on the disk; emptied after ten minutes, leftovers at the next start
  const d = Services.dirsvc.get("TmpD", Ci.nsIFile).clone(); d.append("paneless-" + what); d.createUnique(Ci.nsIFile.DIRECTORY_TYPE, 0o700);
  const t = Cc["@mozilla.org/timer;1"].createInstance(Ci.nsITimer); t.initWithCallback(() => { timers.delete(t); try { d.remove(true); } catch (e) {} }, 600000, Ci.nsITimer.TYPE_ONE_SHOT); timers.add(t); return d;
}
const timers = new Set();
function sweep() { try { for (const f of Services.dirsvc.get("TmpD", Ci.nsIFile).directoryEntries) if (/^paneless-(send|edit)(-\d+)?$/.test(f.leafName) && f.isDirectory() && !f.isSymlink() && Date.now() - f.lastModifiedTime > 86400000) f.remove(true); } catch (e) { err("old files", e); } }
/** saves what is on show. all: with its pictures and style sheets. -> {type, charset, title} */
function persist(b, target, all) {
  return new Promise((ok, no) => b.frameLoader.startPersistence(null, {
    onError: no,
    onDocumentReady(doc) {
      const W = Ci.nsIWebBrowserPersist, p = Cc["@mozilla.org/embedding/browser/nsWebBrowserPersist;1"].createInstance(W), info = { type: doc.contentType, charset: doc.characterSet, title: doc.title };
      p.persistFlags = W.PERSIST_FLAGS_REPLACE_EXISTING_FILES | W.PERSIST_FLAGS_FROM_CACHE | W.PERSIST_FLAGS_AUTODETECT_APPLY_CONVERSION;
      const html = /^(text\/html|application\/xhtml\+xml)$/.test(doc.contentType); let dir = null; if (html && all) { dir = target.clone(); dir.leafName = "page_files"; }
      p.progressListener = { onStateChange(w, r, f, st) { if (!(f & Ci.nsIWebProgressListener.STATE_STOP) || !(f & Ci.nsIWebProgressListener.STATE_IS_NETWORK)) return; if (target.exists()) ok(info); else no(st); }, onProgressChange() {}, onLocationChange() {}, onStatusChange() {}, onSecurityChange() {}, onContentBlockingEvent() {}, QueryInterface: ChromeUtils.generateQI(["nsIWebProgressListener"]) };
      if (html && all) p.saveDocument(doc, target, dir, "text/html", W.ENCODE_FLAGS_ENCODE_BASIC_ENTITIES, 0);
      else p.saveURI(b.currentURI, b.contentPrincipal, doc.cacheKey, doc.referrerInfo, b.cookieJarSettings, doc.postData, null, target, Ci.nsIContentPolicy.TYPE_SAVEAS_DOWNLOAD, win(b).PrivateBrowsingUtils.isBrowserPrivate(b));
    },
  }));
}
const win = b => b.ownerDocument?.defaultView;
const start = (p, args) => { const f = file(p); if (!f.exists()) return false; const q = Cc["@mozilla.org/process/util;1"].createInstance(Ci.nsIProcess); q.init(f); q.runwAsync(args, args.length); return true; };
const say = t => Services.prompt.alert(null, TITLE, t);

/** one HTML text with everything in it: style sheets as text, pictures as data. No script, no frame, no handler goes along. */
async function whole(w, dir, page, charset) {
  const bytes = await IOUtils.read(page); let text; try { text = new TextDecoder(charset || "utf-8").decode(bytes); } catch (e) { text = new TextDecoder().decode(bytes); }
  const doc = new w.DOMParser().parseFromString(text, "text/html"), root = PathUtils.join(dir, "page_files"); let total = 0; const kept = new Map();
  const local = u => { try { u = decodeURIComponent(u.split(/[?#]/)[0]); } catch (e) { return null; } const m = /^(?:\.\/)?(?:page_files\/)?([^\/\\]+)$/.exec(u); return m && m[1] != ".." && m[1] != "." ? PathUtils.join(root, m[1]) : null; };
  const data = async u => {
    const p = local(u); if (!p || !(await IOUtils.exists(p))) return null; if (kept.has(p)) return kept.get(p);
    const b = await IOUtils.read(p); total += b.length; if (total > 25 * 1048576) throw new Error("too large");
    let type = "application/octet-stream"; try { type = Cc["@mozilla.org/mime;1"].getService(Ci.nsIMIMEService).getTypeFromFile(file(p)); } catch (e) { const s = b.slice(0, 4).join(); type = s == "137,80,78,71" ? "image/png" : s.startsWith("255,216") ? "image/jpeg" : s.startsWith("71,73,70") ? "image/gif" : s == "82,73,70,70" ? "image/webp" : type; }
    let s = ""; for (let i = 0; i < b.length; i += 32768) s += String.fromCharCode.apply(null, b.subarray(i, i + 32768)); const out = `data:${type};base64,` + w.btoa(s); kept.set(p, out); return out;
  };
  const css = async (t, depth = 0) => {
    t = t.replace(/\/\*[\s\S]*?\*\//g, "");
    for (const m of [...t.matchAll(/@import\s+(?:url\()?\s*["']?([^"')\s;]+)["']?\s*\)?([^;]*);/gi)]) { const p = depth < 4 && local(m[1]); const s = p && await IOUtils.exists(p) ? await css(await IOUtils.readUTF8(p).catch(() => ""), depth + 1) : ""; t = t.replace(m[0], () => s && m[2].trim() ? `@media ${m[2]} {${s}}` : s); }
    for (const m of [...t.matchAll(/url\(\s*(["']?)([^"')]+)\1\s*\)/gi)]) { if (/^data:/i.test(m[2])) continue; const d = await data(m[2]); if (d) t = t.replaceAll(m[0], () => `url("${d}")`); }
    return t;
  };
  for (const e of doc.querySelectorAll("script, noscript, template, object, embed, applet, link:not([rel~=stylesheet i]), meta[http-equiv], base, input[type=hidden i], input[type=password i]")) e.remove();
  for (const e of doc.querySelectorAll("iframe, frame")) e.remove();
  for (const e of doc.querySelectorAll("link[rel~=stylesheet i]")) { const p = local(e.getAttribute("href") || ""), s = doc.createElement("style"); if (e.media) s.media = e.media; if (p && await IOUtils.exists(p)) s.textContent = (await css(await IOUtils.readUTF8(p).catch(() => ""))).replace(/<\/style/gi, ""); e.replaceWith(s); }
  for (const e of doc.querySelectorAll("style")) if (/url\(|@import/i.test(e.textContent)) e.textContent = (await css(e.textContent)).replace(/<\/style/gi, "");
  for (const e of doc.querySelectorAll("*")) {
    for (const a of [...e.attributes]) {
      if (/^on/i.test(a.name) || /^(href|src|action|formaction)$/i.test(a.name) && /^[\s\x00-\x20]*javascript:/i.test(a.value) || /^(srcset|ping|nonce|integrity)$/i.test(a.name)) e.removeAttribute(a.name);
      else if (a.name == "style" && /url\(/i.test(a.value)) a.value = await css(a.value);
      else if (/^(src|background|poster)$/i.test(a.name) && !/^data:/i.test(a.value)) { const d = await data(a.value); if (d) a.value = d; }
    }
  }
  const m = doc.createElement("meta"); m.setAttribute("charset", "utf-8"); doc.head.prepend(m);
  return "<!DOCTYPE html>\n" + doc.documentElement.outerHTML;
}
const quoted = s => '"' + encodeURIComponent(s.replace(/[\x00-\x1f]+/g, " ")).replace(/'/g, "%27") + '"';
/** Send > Page By E-mail: a new message of Outlook Express with the page itself in it, not only its address. A picture, a PDF or a text goes as a file. */
export async function sendPage(w) {
  const b = w.gBrowser.selectedBrowser; let dir;
  try {
    dir = folder("send"); const page = dir.clone(); page.append("page.html"); const info = await persist(b, page, true), title = b.contentTitle || info.title || b.currentURI.spec, html = /^(text\/html|application\/xhtml\+xml)$/.test(info.type);
    const args = [`subject=${quoted(title)}`];
    if (html) { await IOUtils.writeUTF8(page.path, await whole(w, dir.path, page.path, info.charset)); args.push("format=1", `message='${page.path}'`); }
    else { let n = ""; try { n = decodeURIComponent(b.currentURI.QueryInterface(Ci.nsIURL).fileName); } catch (e) {} n = (n || "page").replace(/[\/\\:*?"<>|,'\x00-\x1f]/g, "_").slice(-100); if (/^\.+$/.test(n)) n = "page"; page.renameTo(null, n); const f = dir.clone(); f.append(n); args.push(`attachment='${Services.io.newFileURI(f).spec.replace(/'/g, "%27")}'`); }
    if (!["/usr/local/bin/paneless-outlook-express", "/usr/local/bin/thunderbird"].some(p => start(p, ["-compose", args.join(",")]))) throw new Error("no mail program");
  } catch (e) { err("Send Page", e); try { dir?.remove(true); } catch (x) {} say(`This page cannot be sent${/too large/.test(e) ? ", because it is too large" : ""}. You can send its address instead: on the File menu, point to Send, and then click Link By E-mail.`); }
}
/** Send > Shortcut to Desktop (question 734 of shdoclc.dll). The shortcut is made by Explorer's own code. */
export function shortcut(w) {
  const b = w.gBrowser.selectedBrowser; if (!Services.prompt.confirm(null, "Internet Explorer", "A shortcut to the current page will be placed on your desktop.")) return;
  if (!start("/usr/lib/paneless/ie-shortcut", [b.currentURI.spec, b.contentTitle || ""])) say("The shortcut could not be created.");
}
/** File > Edit with ...: the source of the page as a file in the program chosen under Internet Options > Programs, Notepad without a choice */
export function editor() {
  const id = PR.getStringPref("paneless.ie.html_editor", ""), dirs = [Services.env.get("XDG_DATA_HOME") || Services.dirsvc.get("Home", Ci.nsIFile).path + "/.local/share", "/usr/local/share", "/usr/share"];
  for (const i of [id, "org.xfce.mousepad.desktop"]) for (const d of dirs) if (/^[\w.-]+\.desktop$/.test(i)) try {
    const f = file(d + "/applications/" + i); if (!f.exists()) continue;
    const s = Cc["@mozilla.org/network/file-input-stream;1"].createInstance(Ci.nsIFileInputStream), l = Cc["@mozilla.org/intl/converter-input-stream;1"].createInstance(Ci.nsIConverterInputStream), o = {}; s.init(f, -1, 0, 0); l.init(s, "UTF-8", 0, 0xFFFD); let t = ""; while (l.readString(65536, o)) t += o.value; l.close();
    return { path: f.path, name: /^Name=(.+)$/m.exec(t)?.[1] || i.replace(".desktop", "") };
  } catch (e) { err("editor", e); }
  return null;
}
export const canEdit = w => /^(https?|file|ftp)$/.test(w.gBrowser.currentURI.scheme) && /^(text\/|application\/xhtml)/.test(w.gBrowser.selectedBrowser.documentContentType || "") && !!editor();
export async function edit(w) {
  const b = w.gBrowser.selectedBrowser, ed = editor(); if (!ed) return;
  try {
    if (b.currentURI.schemeIs("file")) return void start("/usr/bin/gio", ["launch", ed.path, b.currentURI.QueryInterface(Ci.nsIFileURL).file.path]);      // a page of this computer: the file itself
    let n = ""; try { n = decodeURIComponent(b.currentURI.QueryInterface(Ci.nsIURL).fileBaseName); } catch (e) {} n = (n.replace(/[^\w .()-]/g, "_").replace(/^\.+/, "").slice(0, 60) || "index") + ".htm";
    const f = folder("edit"); f.append(n); await persist(b, f, false); start("/usr/bin/gio", ["launch", ed.path, f.path]);
  } catch (e) { err("Edit", e); say("The source of this page cannot be opened."); }
}

/* ---- errors in the scripts of a page: the yellow sign in the status bar, the box, the question about debugging (string 8035 of shdoclc.dll) */
const pages = new WeakMap();                             // browser -> { id of the page's window, list }
const pageOf = b => b.browsingContext?.currentWindowGlobal?.innerWindowId;
export const errorsOf = b => { const p = pages.get(b); return p && p.id == pageOf(b) ? p.list : []; };
const listener = { observe(m) {
  try {
    const e = m.wrappedJSObject, b = e.bc.top.embedderElement; if (!b || !win(b)?.gBrowser) return;
    const id = pageOf(b); let p = pages.get(b); if (!p || p.id != id) pages.set(b, p = { id, list: [], asked: false }); if (p.list.length >= 100) return;
    p.list.push({ line: e.line, char: e.char, text: e.text.replace(/^uncaught (exception: )?/i, ""), url: e.url || b.currentURI.spec }); mark(win(b));
    if (p.asked) return; const debug = !PR.getBoolPref("paneless.ie.no_script_debug", true), show = PR.getBoolPref("paneless.ie.script_errors", false); if (!debug && !show) return; p.asked = true;
    win(b).setTimeout(() => { if (pageOf(b) != id || win(b)?.gBrowser?.selectedBrowser !== b) return; debug ? ask(b, p.list[0]) : box(win(b)); }, 300);
  } catch (e) { /* an error here must not make the next one */ }
} };
function ask(b, e) {
  const w = win(b); if (Services.prompt.confirmEx(null, "Error", `A Runtime Error has occurred.\nDo you wish to Debug?\n\nLine: ${e.line}\nError: ${e.text}`, Services.prompt.STD_YES_NO_BUTTONS, null, null, null, null, {}) != 0) return;
  try { const { require } = ChromeUtils.importESModule("resource://devtools/shared/loader/Loader.sys.mjs"), { gDevTools } = require("devtools/client/framework/devtools"); gDevTools.showToolboxForTab(w.gBrowser.getTabForBrowser(b), { toolId: "jsdebugger" }); } catch (x) { err("debugger", x); }
}
export function box(w) {
  const l = errorsOf(w.gBrowser.selectedBrowser); if (!l.length) return; const o = [...Services.wm.getEnumerator("paneless-ie5:errors")].find(x => x.opener == w); if (o) return o.focus();
  w.openDialog(BASE + "errors.xhtml", "_blank", "chrome,titlebar,dialog=yes,dependent,centerscreen,resizable=no,width=430,height=291", l);
}
function mark(w) {
  const r = w.document.documentElement, on = errorsOf(w.gBrowser.selectedBrowser).length > 0; if (r.hasAttribute("paneless-errors") != on) r.toggleAttribute("paneless-errors", on);
}
function errors(w) {
  const doc = w.document; if (doc.getElementById("paneless-errors")) return; const i = doc.createXULElement("box"); i.id = "paneless-errors"; i.setAttribute("tooltiptext", "Done, but with errors on page."); (doc.querySelector("#browser") || doc.body).append(i);
  i.addEventListener("dblclick", () => box(w)); const p = { onLocationChange: () => mark(w), onStateChange: () => mark(w), QueryInterface: ChromeUtils.generateQI(["nsIWebProgressListener", "nsISupportsWeakReference"]) }; w.gBrowser.addProgressListener(p); w.panelessErrors = p;
}

/* ---- Show friendly URLs: "Shortcut to page.htm at www.site.com" in the status bar (string 8172). The name of the server is always whole. */
function friendly(w) {
  const X = w.XULBrowserWindow, over = X?.setOverLink; if (!over || X.panelessFriendly) return; X.panelessFriendly = true;
  X.setOverLink = function (url, ...a) {
    try { if (url && /^(https?|ftp):/i.test(url) && PR.getBoolPref("paneless.ie.friendly_urls", false)) { const u = Services.io.newURI(url), n = u.QueryInterface(Ci.nsIURL).fileName; url = "Shortcut to " + (n ? n.slice(0, 80) + " at " : "") + u.displayHostPort + (u.schemeIs("https") ? " (Secure Site)" : ""); } } catch (e) {}
    return over.call(this, url, ...a);
  };
}

/* ---- Close unused folders in History and Favorites: opening a folder closes the others beside it */
export function folders(doc) {
  const tree = doc.querySelector("tree"), w = doc.defaultView; if (!tree || tree.panelessFolders) return; tree.panelessFolders = true; let before = new Set();
  const open = () => { const v = tree.view, out = new Map(); if (v) for (let i = 0; i < v.rowCount; i++) if (v.isContainer(i) && v.isContainerOpen(i)) out.set(i, id(v, i)); return out; };
  const id = (v, i) => { let s = v.getCellText(i, tree.columns.getFirstColumn()); for (let p = v.getParentIndex(i); p >= 0; p = v.getParentIndex(p)) s = v.getCellText(p, tree.columns.getFirstColumn()) + "\n" + s; return s; };
  const look = () => {
    const now = open(), names = new Set(now.values()), fresh = [...now].filter(([, n]) => !before.has(n));
    if (PR.getBoolPref("paneless.ie.close_folders", true) && fresh.length == 1 && !(doc.getElementById("search-box")?.value)) { const v = tree.view, [at] = fresh[0], up = v.getParentIndex(at); for (const i of [...now.keys()].reverse()) if (i != at && v.getParentIndex(i) == up) v.toggleOpenState(i); }
    before = new Set(open().values()); if (!names.size) before = new Set();
  };
  for (const t of ["click", "keyup"]) tree.addEventListener(t, () => w.setTimeout(() => { try { look(); } catch (e) { err("folders", e); } }, 0)); w.setTimeout(() => { try { before = new Set(open().values()); } catch (e) {} }, 500);
}

let on = false;
export function begin(w) {
  for (const f of [sizes, errors, friendly]) try { f(w); } catch (e) { err(f.name, e); }
  if (on) return; on = true; Services.obs.addObserver(listener, "paneless-ie5-script-error"); sweep();
}
