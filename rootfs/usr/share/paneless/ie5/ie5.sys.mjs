/* Paneless 2000: the windows, menus and pages of Internet Explorer 5 that Firefox has in a look of its own. Loaded by section 5 of paneless.cfg.
 * - menus as in IE 5.01 (browselc.dll and shdoclc.dll of Windows 2000); every item runs Firefox's own command
 * - Firefox's dialogs and settings pages in the Windows 2000 controls of Outlook Express (/usr/share/paneless/oe/skin); texts and buttons are not touched
 * - Edit > Find and File > Open as the small dialogs of IE 5
 * Security: no answer is given, hidden or shortened here. Certificate errors, blocked pages, permission questions and the padlock stay Firefox's. */
const BASE = "chrome://paneless-ie5/content/", OES = "chrome://paneless-oe/content/skin/";
const { AppConstants } = ChromeUtils.importESModule("resource://gre/modules/AppConstants.sys.mjs");
let handle;
let LIVE, look;                                    // live.sys.mjs: switches and colour schemes of Control Panel while this program runs
const err = (t, e) => { try { Services.console.logStringMessage("paneless-ie5: " + t + ": " + e + "\n" + (e?.stack || "")); } catch (x) {} };
const file = p => { const f = Cc["@mozilla.org/file/local;1"].createInstance(Ci.nsIFile); f.initWithPath(p); return f; };

/* ---- 1. which style sheet goes where. A sheet that is missing is skipped. */
const DIALOG = /^chrome:\/\/(global|mozapps|browser|pippki)\/content\/(?!browser\.xhtml|hiddenWindow|datetimepicker|places\/(bookmarksSidebar|historySidebar)|sidebar\/|syncedtabs|webext-panels|aboutDialog|megalist).*\.xhtml/;
const PAGE = /^about:(preferences|settings|addons|support|config|policies|license|rights|buildconfig|certificate|profiles|downloads|processes|telemetry|networking|memory|logins|robots|sessionrestore|unloads|webrtc|studies|protections|cache|compat|crashes|logging|third-party|windows-messages|serviceworkers|url-classifier|about)(?=[?#]|$)/;
const ERRORS = /^about:(neterror|certerror|httpsonlyerror|blocked)(?=[?#]|$)/;
const IMPORT = /^chrome:\/\/browser\/content\/migration\/migration-dialog-window\.html/;
const CALENDAR = /^chrome:\/\/global\/content\/datetimepicker\.xhtml/;
const SHEETS = [[/^chrome:\/\//, OES + "menus.css"], [CALENDAR, BASE + "skin/calendar.css"], [DIALOG, OES + "tbdialog.css"], [DIALOG, BASE + "skin/dialog.css"], [/^chrome:\/\/mozapps\/content\/downloads\/unknownContentType\.xhtml/, BASE + "skin/download.css"], [PAGE, OES + "tbpage.css"], [PAGE, BASE + "skin/pages.css"], [/^chrome:\/\/browser\/content\/browser\.xhtml/, BASE + "skin/window.css"], [/^chrome:\/\/browser\/content\/browser\.xhtml/, BASE + "skin/iebar.css"],
  [/^chrome:\/\/browser\/content\/places\/(bookmarksSidebar|historySidebar)\.xhtml/, BASE + "skin/bar.css"],
  ...["tbdialog.css", "tbpage.css"].map(f => [IMPORT, OES + f]), [IMPORT, BASE + "skin/pages.css"], [IMPORT, BASE + "skin/import.css"]];
function dress(doc) {
  const win = doc?.defaultView, uri = doc?.documentURI; if (!win || !uri) return;
  for (const [re, url] of SHEETS) if (re.test(uri)) try { win.windowUtils.loadSheetUsingURIString(url, win.windowUtils.USER_SHEET); } catch (e) { err("sheet " + url, e); }
  if (look?.sheet() && /^chrome:/.test(uri)) try { win.windowUtils.loadSheetUsingURIString(look.sheet(), win.windowUtils.USER_SHEET); for (const [re, url] of SHEETS) if (re.test(uri)) { win.windowUtils.removeSheetUsingURIString(url, win.windowUtils.USER_SHEET); win.windowUtils.loadSheetUsingURIString(url, win.windowUtils.USER_SHEET); } } catch (e) {}
}

/* ---- 2. menus */
/** Import and Export: Firefox's own import window by itself. Its menu command would open the whole settings page behind it. */
const importWizard = w => {
  try {
    const url = "chrome://browser/content/migration/migration-dialog-window.html", o = [...Services.wm.getEnumerator(null)].find(x => x.location?.href == url); if (o) return o.focus();
    const d = w.openDialog(url, "_blank", "chrome,titlebar,dialog=yes,dependent,centerscreen,resizable=no,width=440,height=200", { options: { entrypoint: "file_menu" } });
    d.addEventListener("load", () => { d.document.title = "Import/Export Wizard"; }, { once: true });
  } catch (e) { err("import", e); RUN(w, "menu_importFromAnotherBrowser"); }
};
const RUN = (win, id) => { const c = win.document.getElementById(id); c && c.doCommand(); };
const start = (paths, args) => { for (const p of paths) try { const f = file(p); if (!f.exists()) continue; const q = Cc["@mozilla.org/process/util;1"].createInstance(Ci.nsIProcess); q.init(f); q.runAsync(args, args.length); return true; } catch (e) { err(p, e); } return false; };
const OE = ["/usr/local/bin/paneless-outlook-express", "/usr/local/bin/thunderbird"];
const bar = (w, id) => (w.SidebarController || w.SidebarUI).toggle(id);
const barOpen = (w, id) => { const s = w.SidebarController || w.SidebarUI; return s.isOpen && s.currentID == id; };
const spec = w => w.gBrowser.currentURI.spec;
const dlg = (w, f, wd, h) => { const o = [...Services.wm.getEnumerator("paneless-ie5:" + f)].find(x => x.opener == w); if (o) return o.focus(); w.openDialog(BASE + f + ".xhtml", "_blank", `chrome,titlebar,dialog=yes,dependent,centerscreen,resizable=no,width=${wd},height=${h}`, w); };
const find = w => dlg(w, "find", 362, 91);
const IEBAR = ChromeUtils.importESModule(BASE + "iebar.sys.mjs?" + (() => { try { return file("/usr/share/paneless/ie5/iebar.sys.mjs").lastModifiedTime; } catch (e) { return 0; } })());
const module = n => ChromeUtils.importESModule(BASE + n + "?" + (() => { try { return file("/usr/share/paneless/ie5/" + n).lastModifiedTime; } catch (e) { return 0; } })());
const MORE = module("more.sys.mjs"), ZONES = module("zones.sys.mjs"), ASK = module("questions.sys.mjs"), DATES = module("dates.sys.mjs");      // commands and switches; the security zones
export const sendPage = w => MORE.sendPage(w);
const S = null;                                                    // separator
// [text with & before the underlined letter, shortcut, what it does, {off, check, id}]; an array of these = submenu
const mailItems = [["Read &Mail", "", () => start(OE, [])], ["Ne&w Message...", "", () => start(OE, ["-compose"])], ["Send a &Link...", "", w => RUN(w, "menu_sendLink")], ["Send &Page...", "", w => MORE.sendPage(w)], S, ["Read &News", "", () => start(OE, [])]];
const cb = (w, c) => { const m = w.document.getElementById("paneless-orig-" + c) || w.document.getElementById(c); return m && m.getAttribute("disabled") == "true"; };
const cmdOff = c => w => w.document.getElementById(c)?.getAttribute("disabled") == "true";
const TOOLBARS = [["&Standard Buttons", "", w => tool(w, "paneless-buttons-bar"), { check: w => !w.document.getElementById("paneless-buttons-bar")?.collapsed }], ["&Address Bar", "", () => IEBAR.address(!IEBAR.address()), { check: () => IEBAR.address() }], ["&Links", "", () => IEBAR.links(!IEBAR.links()), { check: () => IEBAR.links() }], ["&Radio", "", () => {}, { off: () => true }], S, ["&Customize...", "", () => IEBAR.customize()]];
const TEXTSIZE = [["Lar&gest", 4], ["&Larger", 3], ["&Medium", 2], ["&Smaller", 1], ["Sm&allest", 0]].map(([t, n]) => [t, "", () => MORE.textSize(n), { check: () => MORE.textSize() == n, radio: true }]);
const MENUS = {
  "menu_FilePopup": [
    ["&New", [["&Window", "Ctrl+N", w => w.OpenBrowserWindow()], ["&InPrivate Window", "Ctrl+Shift+P", w => w.OpenBrowserWindow({ private: true })], S, ["&Message", "", () => start(OE, ["-compose"])], ["&Contact", "", () => start(OE, ["-addressbook"])]]],
    ["&Open...", "Ctrl+O", w => dlg(w, "open", 341, 145)], ["Ed&it with Notepad", "", w => MORE.edit(w), { off: w => !MORE.canEdit(w), text: () => "Edit with " + (MORE.editor()?.name || "Notepad") }], ["&Save", "Ctrl+S", w => w.saveBrowser(w.gBrowser.selectedBrowser), { off: cmdOff("Browser:SavePage") }], ["Save &As...", "", w => w.saveBrowser(w.gBrowser.selectedBrowser), { off: cmdOff("Browser:SavePage") }], S,
    ["Page Set&up...", "", w => dlg(w, "page", 387, 379)], ["&Print...", "Ctrl+P", w => RUN(w, "cmd_print"), { off: cmdOff("cmd_print") }], S,
    ["S&end", [["&Page By E-mail...", "", w => MORE.sendPage(w)], ["&Link By E-mail...", "", w => RUN(w, "menu_sendLink")], ["&Shortcut to Desktop", "", w => MORE.shortcut(w), { off: w => !/^(https?|ftp|file)$/.test(w.gBrowser.currentURI.scheme) }]]], S,
    ["&Import and Export...", "", importWizard], S,
    ["P&roperties", "", w => RUN(w, "View:PageInfo")], ["&Work Offline", "", w => w.BrowserOffline.toggleOfflineStatus(), { check: () => Services.io.offline }], ["&Close", "", w => RUN(w, "cmd_closeWindow")]],
  "menu_EditPopup": [["Cu&t", "Ctrl+X", w => w.goDoCommand("cmd_cut"), { off: cmdOff("cmd_cut") }], ["&Copy", "Ctrl+C", w => w.goDoCommand("cmd_copy"), { off: cmdOff("cmd_copy") }], ["&Paste", "Ctrl+V", w => w.goDoCommand("cmd_paste"), { off: cmdOff("cmd_paste") }], S,
    ["Select &All", "Ctrl+A", w => w.goDoCommand("cmd_selectAll")], S, ["&Find (on This Page)...", "Ctrl+F", find]],
  "menu_viewPopup": [
    ["&Toolbars", TOOLBARS],
    ["&Explorer Bar", [["&Search", "Ctrl+E", w => w.document.getElementById("paneless-search-button")?.doCommand()], ["&Favorites", "Ctrl+I", w => bar(w, "viewBookmarksSidebar"), { check: w => barOpen(w, "viewBookmarksSidebar") }], ["&History", "Ctrl+H", w => bar(w, "viewHistorySidebar"), { check: w => barOpen(w, "viewHistorySidebar") }]]], S,
    ["G&o To", [["&Back", "Alt+Left Arrow", w => RUN(w, "Browser:Back"), { off: w => !w.gBrowser.canGoBack }], ["&Forward", "Alt+Right Arrow", w => RUN(w, "Browser:Forward"), { off: w => !w.gBrowser.canGoForward }], S, ["&Home Page", "Alt+Home", w => w.BrowserCommands.home()]]],
    ["Sto&p", "Esc", w => RUN(w, "Browser:Stop"), { off: cmdOff("Browser:Stop") }], ["&Refresh", "F5", w => RUN(w, "Browser:Reload")], S,
    ["Te&xt Size", TEXTSIZE],
    ["Enco&ding", [["&Auto-Select", "", w => w.BrowserCommands?.forceEncodingDetection ? w.BrowserCommands.forceEncodingDetection() : RUN(w, "repair-text-encoding"), { off: w => !w.gBrowser.selectedBrowser.mayEnableCharacterEncodingMenu }]]], S,
    ["Sour&ce", "", w => RUN(w, "View:PageSource")], ["&Full Screen", "F11", w => RUN(w, "View:FullScreen"), { check: w => w.fullScreen }]],
  "menu_ToolsPopup": [["&Mail and News", mailItems], ["&Synchronize...", "", () => start(["/usr/local/bin/paneless-cpl2"], ["sync"])], ["Windows &Update", "", () => start(["/usr/local/bin/paneless-windowsupdate"], [])], S, ["Show &Related Links", "", () => {}, { off: () => true }], ["Do&wnloads...", "Ctrl+Shift+Y", w => w.document.getElementById("Tools:Downloads")?.doCommand()], S],
  "menu_HelpPopup": [["&Contents and Index", "", () => start(["/usr/local/bin/paneless-help"], []), { id: "x-help" }], ["&Tip of the Day", "", () => {}, { off: () => true }], ["For &Netscape Users", "", () => {}, { off: () => true }], ["Online &Support", "", w => w.openTrustedLinkIn("https://support.microsoft.com/", "window")],
    ["Report &Deceptive Site...", "", w => RUN(w, "menu_HelpPopup_reportPhishingtoolmenu"), { off: w => w.document.getElementById("menu_HelpPopup_reportPhishingtoolmenu")?.disabled }], S, ["&About Internet Explorer", "", w => dlg(w, "about", 357, 299)]],
};
const KEEP = { "menu_ToolsPopup": ["paneless-internet-options"] };          // items of our other packages, shown after ours
const tool = (w, id) => { const t = w.document.getElementById(id); w.setToolbarVisibility(t, t.collapsed); };
function build(win, pop, list, first) {
  const doc = win.document, made = [];
  for (const it of list) {
    let n;
    if (!it) n = doc.createXULElement("menuseparator");
    else {
      const sub = Array.isArray(it[1]) ? it[1] : null; n = doc.createXULElement(sub ? "menu" : "menuitem");
      const k = it[0].indexOf("&"); n.setAttribute("label", it[0].replace("&", "")); if (k >= 0) n.setAttribute("accesskey", it[0][k + 1]);
      if (sub) { const p = doc.createXULElement("menupopup"); build(win, p, sub); n.append(p); }
      else {
        const o = it[3] || {}; if (it[1]) n.setAttribute("acceltext", it[1]); if (o.check) n.setAttribute("type", o.radio ? "radio" : "checkbox"); n.oe = o;
        n.addEventListener("command", ev => { ev.stopPropagation(); try { it[2](win); } catch (e) { err(it[0], e); } });
      }
    }
    n.setAttribute("paneless-ie5", "true"); if (first) pop.insertBefore(n, first); else pop.append(n); made.push(n);
  }
  pop.addEventListener("popupshowing", ev => { if (ev.target != pop) return; for (const n of made) { const o = n.oe; if (!o) continue;
    try { if (o.text) n.setAttribute("label", o.text(win)); if (o.off) n.toggleAttribute("disabled", !!o.off(win)); if (o.check) { if (o.check(win)) n.setAttribute("checked", "true"); else n.removeAttribute("checked"); } } catch (e) { err(n.getAttribute("label"), e); } } });
  return made;
}
function menus(win) {
  const doc = win.document;
  for (const [id, list] of Object.entries(MENUS)) {
    const pop = doc.getElementById(id); if (!pop || pop.querySelector("[paneless-ie5]")) continue;
    const first = pop.firstChild; for (const c of [...pop.children]) if (!(KEEP[id] || []).includes(c.id)) c.setAttribute("paneless-orig", "true");
    build(win, pop, list, first);
  }
  // Favorites: no word of "bookmarks"
  const other = doc.getElementById("menu_unsortedBookmarks"); if (other) { other.removeAttribute("data-l10n-id"); other.setAttribute("label", "Other Favorites"); }
  for (const id of ["history-menu", "menu_unsortedBookmarks"]) if (id == "history-menu") doc.getElementById(id)?.setAttribute("hidden", "true");
}

/* ---- 3. the right-click menu of a page */
function contextMenu(win) {
  const doc = win.document, pop = doc.getElementById("contentAreaContextMenu"); if (!pop || pop.panelessIE5) return; pop.panelessIE5 = true;
  const it = (text, id, fn, off) => [text, "", w => fn ? fn(w) : RUN(w, id), { off: w => off ? off(w) : id ? ((e => !e || e.disabled || e.hasAttribute("disabled") && e.getAttribute("disabled") != "false")(w.document.getElementById(id))) : !fn }];
  const props = it("P&roperties", "View:PageInfo"), fav = it("Add to &Favorites...", "Browser:AddBookmarkAs");
  const edit = [it("Cu&t", "context-cut"), it("&Copy", "context-copy"), it("&Paste", "context-paste")];
  const L = {
    page: [it("&Back", "Browser:Back"), it("F&orward", "Browser:Forward"), S, it("Select &All", "context-selectall"), it("&Paste", "", null), S, fav, it("&View Source", "View:PageSource"), S, it("Pr&int", "cmd_print"), it("&Refresh", "Browser:Reload"), S, props],
    link: [it("&Open", "", w => { const g = w.gContextMenu; w.openLinkIn(g.linkURL, "current", linkArgs(g)); }), it("Open in &New Window", "context-openlink"), it("Save Target &As...", "context-savelink"), it("&Print Target", "", null), S, it("Cu&t", "", null), it("&Copy", "context-copy"), it("Copy Shor&tcut", "context-copylink"), it("&Paste", "", null), S, it("Add to &Favorites...", "context-bookmarklink"), S, props],
    image: [it("&Open Link", "", w => { const g = w.gContextMenu; w.openLinkIn(g.linkURL, "current", linkArgs(g)); }, w => !w.gContextMenu?.onLink), it("Open Link in &New Window", "context-openlink", null, w => !w.gContextMenu?.onLink), it("Save Target &As...", "context-savelink", null, w => !w.gContextMenu?.onLink), S, it("&Show Picture", "context-reloadimage"), it("&Save Picture As...", "context-saveimage"), it("Set as &Wallpaper", "context-setDesktopBackground"), S, it("Cu&t", "", null), it("&Copy", "context-copyimage-contents"), it("Copy Shor&tcut", "context-copylink", null, w => !w.gContextMenu?.onLink), it("&Paste", "", null), S, it("Add to &Favorites...", "context-bookmarklink", null, w => !w.gContextMenu?.onLink), S, props],
    text: [...edit, it("Select &All", "context-selectall"), S, it("Pr&int", "context-print-selection")],
    field: [it("&Undo", "context-undo"), S, ...edit, it("&Delete", "context-delete"), S, it("Select &All", "context-selectall")],
  };
  const linkArgs = g => ({ triggeringPrincipal: g.principal, csp: g.csp, policyContainer: g.policyContainer, referrerInfo: g.contentData.linkReferrerInfo || g.contentData.referrerInfo, charset: g.contentData.charSet, frameID: g.contentData.frameID });
  const groups = {}; for (const k of Object.keys(L)) { groups[k] = build(win, pop, L[k]); for (const n of groups[k]) n.hidden = true; }
  // Firefox's own entries stay only where Windows had none and the user would lose something: film and sound, saved passwords, spelling, PDF, frames
  const own = /^context-(media-|video|leave|savevideo|saveaudio|playbackrate|passwordmgr|manage-saved|use-saved|showonlythisframe|frame|pdfjs|spell|fill-login|suggest)|^(spell|fill-login|use-|manage-saved|passwordmgr|generate|pdfjs|frame)/;
  pop.addEventListener("popupshowing", ev => {
    if (ev.target != pop) return; const g = win.gContextMenu; if (!g) return;
    const k = g.onTextInput ? "field" : g.onImage || g.onCanvas ? "image" : g.isTextSelected || g.isContentSelected ? (g.onLink ? "link" : "text") : g.onLink ? "link" : g.onVideo || g.onAudio ? "" : "page";
    for (const [n, list] of Object.entries(groups)) for (const e of list) e.hidden = n != k;
    let last = true; const orig = [...pop.children].filter(e => !e.hasAttribute("paneless-ie5"));
    for (const e of orig) { const keep = e.localName != "menuseparator" && own.test(e.id) && !e.hidden && k != "page" && k != "link"; e.toggleAttribute("paneless-orig", !keep); }
  });
}

/* ---- padlock: IE 5 shows it in the status bar. The verdict is Firefox's (gIdentityHandler); nothing is decided here. */
function padlock(win) {
  const doc = win.document, ih = win.gIdentityHandler; if (!ih || doc.getElementById("paneless-padlock")) return;
  const b = doc.createXULElement("toolbarbutton"); b.id = "paneless-padlock"; doc.documentElement.querySelector("body, #browser")?.append(b);
  const show = () => {
    let st = "", tip = "";
    try {
      const web = win.gBrowser.currentURI.schemeIs("https"), S = Ci.nsIWebProgressListener, f = win.gBrowser.securityUI?.state || 0;
      if (web && !(f & S.STATE_IS_SECURE) || f & (S.STATE_CERT_USER_OVERRIDDEN | S.STATE_LOADED_MIXED_ACTIVE_CONTENT | S.STATE_LOADED_MIXED_DISPLAY_CONTENT) || f & S.STATE_IS_BROKEN) { st = "broken"; tip = "The connection to this site is not fully secure. Click for details."; }
      else if (web && f & S.STATE_IS_SECURE) { st = "secure"; tip = "SSL Secured. Click for details."; }
      else tip = win.gBrowser.currentURI.schemeIs("http") ? "The connection to this site is not encrypted. Click for details." : "";
    } catch (e) { err("padlock", e); st = "broken"; }
    b.setAttribute("state", st); b.setAttribute("tooltiptext", tip);
  };
  // as in IE 5 the padlock leads to the certificate: Firefox's own Page Info window, page Security (site, owner, encryption, View Certificate)
  b.addEventListener("command", () => { try { win.BrowserCommands.pageInfo(null, "securityTab"); } catch (e) { err("site information", e); RUN(win, "View:PageInfo"); } });
  win.gBrowser.addTabsProgressListener({ onSecurityChange: show, onLocationChange: () => win.setTimeout(show, 0) }); show();
}

/* ---- 4. one page per window: what would open a tab opens a window, as in IE 5 */
function keysAndTabs(win) {
  const doc = win.document, bc = win.BrowserCommands; if (!bc || bc.paneless) return; bc.paneless = true;
  const old = bc.openTab; bc.openTab = function (o) { try { win.OpenBrowserWindow(); } catch (e) { err("window", e); return old.call(this, o); } };
  // Ctrl+I = Favorites bar and Ctrl+E = Search bar in IE 5; page information stays under File > Properties
  win.addEventListener("keydown", ev => {
    if (!ev.ctrlKey || ev.altKey || ev.metaKey || ev.defaultPrevented) return; const c = ev.key.toLowerCase();
    const f = !ev.shiftKey && { i: () => bar(win, "viewBookmarksSidebar"), f: () => find(win), o: () => dlg(win, "open", 341, 145), l: () => dlg(win, "open", 341, 145) }[c];
    if (f) { ev.preventDefault(); ev.stopImmediatePropagation(); f(); }
  }, { capture: true, mozSystemGroup: true });
}

/** The underlined letters of the menus are hidden until Alt is pressed, Windows 2000's setting ("Hide keyboard navigation indicators until I use
 * the Alt key") and what every other window here does. Only the drawn label loses its letter; the menu keeps it, Alt+F works all the same. */
function letters(win) {
  const bar = win.document.getElementById("main-menubar"); if (!bar) return; let keys = false, active = false;
  const dress = box => { for (const m of box.children) { const l = m.querySelector?.(":scope > label:is(.menubar-text, .menu-text)"), k = m.getAttribute("accesskey"); if (l && k) keys ? l.setAttribute("accesskey", k) : l.removeAttribute("accesskey"); } };
  const show = on => { on ||= !!LIVE?.cuesAlways(); if (on != keys) { keys = on; dress(bar); } };       // or always there, if that setting is cleared
  dress(bar); show(false); win.addEventListener("activate", () => active || show(false));
  win.addEventListener("keydown", ev => { if (ev.key == "Alt" || ev.key == "F10" || ev.key == "ContextMenu") show(true); }, { capture: true, mozSystemGroup: true });
  win.addEventListener("keyup", ev => { if (ev.key == "Alt") win.setTimeout(() => active || show(false), 50); }, { capture: true, mozSystemGroup: true });
  win.addEventListener("mousedown", () => show(false), { capture: true, mozSystemGroup: true });
  bar.addEventListener("DOMMenuBarActive", () => { active = true; }); bar.addEventListener("DOMMenuBarInactive", () => { active = false; show(false); });
  win.addEventListener("popupshowing", ev => { if (ev.target.localName == "menupopup") dress(ev.target); });
  win.addEventListener("deactivate", () => active || show(false));
}

/** [[letter, folder]] of the sticks and discs, with the letters of My Computer (the udev helper writes them to /run/paneless-drives) */
function drives() {
  const out = [];
  try {
    const f = Cc["@mozilla.org/network/file-input-stream;1"].createInstance(Ci.nsIFileInputStream), c = Cc["@mozilla.org/intl/converter-input-stream;1"].createInstance(Ci.nsIConverterInputStream), o = {};
    f.init(file("/proc/self/mounts"), -1, 0, 0); c.init(f, "UTF-8", 0, 0xFFFD);                // the kernel says that this file is empty: read until nothing comes
    let t = ""; while (c.readString(65536, o)) t += o.value; c.close();
    const at = new Map(t.split("\n").map(l => l.split(" ")).filter(([, dir]) => /^\/(run\/media|media|mnt)\//.test(dir)).map(([dev, dir]) => [dev, dir.replace(/\\([0-7]{3})/g, (_, n) => String.fromCharCode(parseInt(n, 8)))]));
    for (const e of file("/run/paneless-drives").directoryEntries) if (/^[A-Z]$/.test(e.leafName)) { const dir = at.get("/dev/" + readText(Services.io.newFileURI(e).spec).trim()); if (dir) out.push([e.leafName, dir]); }
  } catch (e) { err("drives", e); }
  return out;
}
/** [letter, folder] of the drive a file lies on */
const drive = p => /^\/(run\/media|media|mnt)\//.test(p) && drives().find(([, dir]) => p == dir || p.startsWith(dir + "/")) || ["C", ""];

/** Files of this computer in the Address bar as Windows writes them, C:\\home\\user\\page.htm, both shown and typed. Without this a typed path went to the
 *  search engine. Only an address that Firefox itself says is a file is shown this way; a Web archive shows its own file (paneless-mht notes it beside
 *  the unpacked page, in a folder no Web page can write to). */
function paths(win) {
  const bar = win.gURLBar; if (!bar?.setURI || bar.panelessPaths) return; bar.panelessPaths = true;
  const winPath = p => { const [letter, root] = drive(p); return letter + ":" + (p.slice(root.length) || "/").replace(/\//g, "\\"); }, MHT = Services.dirsvc.get("Home", Ci.nsIFile).path + "/.cache/paneless/mht/";
  win.panelessWinPath = winPath;                               // the title bar (paneless.cfg) and the download window (dl.js) say the same
  const X = win.XULBrowserWindow, over = X?.setOverLink;     // and the status bar, over a link: file:///E:/page.htm
  if (over) X.setOverLink = function (url, ...a) {
    try { if (/^file:\/\/\//.test(url)) { const u = Services.io.newURI(url); url = "file:///" + winPath(u.QueryInterface(Ci.nsIFileURL).file.path).replace(/\\/g, "/") + (u.hasRef ? "#" + u.ref : ""); } } catch (e) {}
    return over.call(this, url, ...a);
  };
  const shown = uri => {
    if (!uri?.schemeIs("file")) return null; const p = uri.QueryInterface(Ci.nsIFileURL).file.path;
    if (p.startsWith(MHT)) try { const s = readText(MHT_NOTE(p)).trim(); if (s.startsWith("/")) return winPath(s); } catch (e) {}
    return winPath(p) + (uri.hasRef ? "#" + uri.ref : "");
  };
  const MHT_NOTE = p => Services.io.newFileURI(file(p.slice(0, p.lastIndexOf("/")) + "/archive.path")).spec;
  const root = text => /^c:/i.test(text) ? "/" : drives().find(([l]) => l == text[0].toUpperCase())?.[1];         // undefined: a drive without a disc, a network drive
  /** the real name of a typed path: capital and small letters are the same to Windows. null: there is none */
  const real = text => {
    let f = file(root(text) || "/");
    for (const n of text.slice(2).split(/[\\/]+/).filter(Boolean)) {
      if (n == "." || n == "..") return null; let next = f.clone(); next.append(n);
      if (!next.exists()) { next = null; try { for (const e of f.directoryEntries) if (e.leafName.toLowerCase() == n.toLowerCase()) { next = e; break; } } catch (e) {} }
      if (!next) return null; f = next;
    }
    return f;
  };
  const old = bar.setURI;
  bar.setURI = function (...a) {
    const r = old.apply(this, a);
    try { const b = win.gBrowser.selectedBrowser, s = b.userTypedValue === null && shown(b.currentURI); if (s && this.value && this.value != s) this.value = s; } catch (e) { err("address", e); }
    return r;
  };
  const go = bar.handleCommand;
  bar.handleCommand = function (...a) {
    const t = (this.value || "").trim().replace(/^"(.*)"$/, "$1");
    if (!/^[a-z]:([\\/]|$)/i.test(t)) return go.apply(this, a);
    const b = win.gBrowser.selectedBrowser, here = shown(b.currentURI);
    this.view?.close?.();
    if (here && here == t) { b.userTypedValue = null; win.BrowserCommands.reload(); b.focus(); return; }
    const known = root(t), [path, ref] = known ? t.split("#", 2) : [t], f = known ? real(t) || real(path) : null;
    if (known && !f) return Services.prompt.alert(win, "Microsoft Internet Explorer", `Cannot find '${t}'. Make sure the path or Internet address is correct.`);
    b.userTypedValue = null; this.setURI();
    if (!f || f.isDirectory()) start(["/usr/local/bin/paneless-explorer"], [t]);                       // a folder or another drive: Explorer, as in Windows
    else if (/\.mht(ml)?$/i.test(f.leafName)) start(["/usr/local/bin/paneless-mht"], [f.path]);
    else { b.fixupAndLoadURIString(Services.io.newFileURI(f).spec + (ref && !real(t) ? "#" + ref : ""), { triggeringPrincipal: Services.scriptSecurityManager.getSystemPrincipal() }); b.focus(); }
  };
  try { bar.setURI(); } catch (e) { err("address", e); }
}

/** the bars at the left carry the names of Internet Explorer; other places of Firefox that open its own About window get ours */
/** the Standard Buttons toolbar as chosen in Customize; the right button on the bars shows the same menu as View > Toolbars */
function bars(win) {
  const doc = win.document; IEBAR.start(win, TEXTSIZE, build);
  if (doc.getElementById("paneless-bars-menu")) return;
  const p = doc.createXULElement("menupopup"); p.id = "paneless-bars-menu"; build(win, p, TOOLBARS); doc.getElementById("mainPopupSet").append(p);
  for (const id of ["toolbar-menubar", "paneless-buttons-bar", "nav-bar"]) doc.getElementById(id)?.setAttribute("context", p.id);
}
function names(win) {
  const doc = win.document; win.openAboutDialog = () => dlg(win, "about", 357, 299);
  // Add to Favorites: Firefox hangs its box on the star in the Address bar, which IE 5 does not have, so nothing happened at all. Its other window for this, as a real one:
  win.PlacesCommandHook.bookmarkPage = async () => {
    const b = win.gBrowser.selectedBrowser, uri = Services.io.createExposableURI(b.currentURI);
    await win.PlacesUIUtils.showBookmarkDialog({ action: "add", type: "bookmark", uri, title: b.contentTitle || uri.spec, hiddenRows: ["tags", "keyword", "location"] }, { openDialog: (...a) => win.openDialog(...a) });
  };
  const lbl = () => { const c = (win.SidebarController || win.SidebarUI).currentID, t = doc.getElementById("sidebar-title"), n = { viewBookmarksSidebar: "Favorites", viewHistorySidebar: "History" }[c]; if (t && n && t.value != n) { t.removeAttribute("data-l10n-id"); t.value = n; } };
  const t = doc.getElementById("sidebar-title"); if (t) { new win.MutationObserver(lbl).observe(t, { attributes: true }); lbl(); }
}

/** The page of a crashed page: Firefox ticks "send a report" by itself, and Refresh would then send one. Here only the user's own click does. */
function crashed(doc) {
  doc.addEventListener("AboutTabCrashedReady", () => { for (const id of ["sendReport", "includeURL", "autoSubmit"]) { const c = doc.getElementById(id); if (c) c.checked = false; } const o = doc.getElementById("options"); if (o) o.hidden = true; }, { once: true });
}
function ready(doc) {
  dress(doc); const win = doc.defaultView; if (!win) return;
  if (/^about:tabcrashed\b/.test(doc.documentURI)) { crashed(doc); return; }
  if (CALENDAR.test(doc.documentURI)) { try { DATES.calendar(win); } catch (e) { err("calendar", e); } return; }
  if (/^chrome:\/\/browser\/content\/places\/(bookmarksSidebar|historySidebar)\.xhtml/.test(doc.documentURI)) win.addEventListener("load", () => MORE.folders(doc), { once: true });
  if (/^chrome:\/\/browser\/content\/browser\.xhtml/.test(doc.documentURI)) { try { if (doc.documentElement.getAttribute("windowtype") == "navigator:browser") { menus(win); contextMenu(win); } } catch (e) { err("menus", e); } return; }
  if (DIALOG.test(doc.documentURI) && win.browsingContext.topChromeWindow == win) { const r = doc.documentElement; if (!r.hasAttribute("icon")) r.setAttribute("icon", "main-window"); }
  if (DIALOG.test(doc.documentURI) || doc.documentURI.startsWith(BASE)) if (win.browsingContext.topChromeWindow == win) win.addEventListener("load", () => LIVE?.snap(win), { once: true });
  if (/^chrome:\/\/global\/content\/commonDialog\.xhtml/.test(doc.documentURI)) win.addEventListener("load", () => messageBox(win, doc), { once: true });
  if (/^chrome:\/\/mozapps\/content\/downloads\/unknownContentType\.xhtml/.test(doc.documentURI)) win.addEventListener("load", () => win.setTimeout(() => { try { fileDownload(win, doc); } catch (e) { err("File Download", e); } }, 0), { once: true });
  if (/^chrome:\/\/(paneless-ie5|mozapps\/content\/downloads\/unknownContentType|browser\/content\/places\/bookmarkProperties|global\/content\/commonDialog)/.test(doc.documentURI) && win.browsingContext.topChromeWindow == win) win.addEventListener("load", () => { try { ChromeUtils.importESModule("chrome://paneless-oe/content/dialogs/caption.sys.mjs").caption(win, {}); } catch (e) { err("caption", e); } }, { once: true });
}
const readText = u => { const c = Services.io.newChannelFromURI(Services.io.newURI(u), null, Services.scriptSecurityManager.getSystemPrincipal(), null, Ci.nsILoadInfo.SEC_ALLOW_CROSS_ORIGIN_SEC_CONTEXT_IS_NULL, Ci.nsIContentPolicy.TYPE_OTHER), i = c.open(), s = Cc["@mozilla.org/scriptableinputstream;1"].createInstance(Ci.nsIScriptableInputStream); s.init(i); let t = "", d; while ((d = s.read(65536))) t += d; s.close(); return t; };
/** Settings pages that run in a web process (saved passwords, certificates) get the sheet of the others through a user sheet of their own. */
function pageSheet() {
  const read = readText;
  const css = [OES + "tbdialog.css", OES + "tbpage.css", BASE + "skin/pages.css"].map(u => read(u).replace(/\/\*[\s\S]*?\*\//g, "").replace(/@(import|namespace)[^;]*;/g, "").replace(/url\("(ctl|art)\//g, 'url("' + OES + "$1/")).join("\n");
  return "data:text/css;charset=utf-8," + encodeURIComponent('@namespace xul "http://www.mozilla.org/keymaster/gatekeeper/there.is.only.xul"; @-moz-document url-prefix("about:logins"), url-prefix("about:rights"), url-prefix("about:protections"), url-prefix("about:downloads") {' + css + "}");
}
/** "File Download" as in IE 5 (dialog 4416 of shdoclc.dll). Firefox's own choices, button delay and checks stay underneath: ours only say it in the words
 *  of Internet Explorer. The server's name is always shown in full, only the name of the file is shortened. */
function fileDownload(win, doc) {
  const $ = id => doc.getElementById(id), H = "http://www.w3.org/1999/xhtml", d = win.dialog, dlg = $("unknownContentType"), L = d.mLauncher; if (!L) return;
  const mk = (t, id, x, y, w, h, text) => { const e = doc.createElementNS(H, t); e.id = id; e.className = "m"; e.style.cssText = `left:${x}px;top:${y}px;width:${w}px;height:${h}px`; if (text) e.textContent = text; $("container").append(e); return e; };
  let host = ""; try { host = L.source.displayHostPort; } catch (e) {} host ||= $("source").value;
  let name = $("location").value; if (name.length > 70) name = name.slice(0, 40) + "..." + name.slice(-25);
  mk("div", "m-pic", 12, 11, 120, 228); mk("div", "m-a", 149, 11, 273, 29, "You have chosen to download a file from this location.");
  const f = mk("div", "m-file", 150, 41, 273, 44, name + " from " + host); f.setAttribute("tooltiptext", $("location").value + "\n" + d.mSourcePath);
  mk("div", "m-q", 149, 89, 273, 13, "What would you like to do with this file?"); mk("div", "m-line", 12, 250, 412, 2);
  const program = /\.(exe|msi|bat|cmd|com|deb|appimage|flatpakref|snap)$/i.test($("location").value), it = program ? "program" : "file";
  const label = (e, t, k) => { e.removeAttribute("data-l10n-id"); e.label = t; e.accessKey = k; };
  label($("open"), program ? "Run this program from its current location" : "Open this file from its current location", program ? "R" : "O"); label($("save"), `Save this ${it} to disk`, "S");
  if ($("normalBox").collapsed || $("basicBox").collapsed === false) $("open").disabled = true;                    // Firefox offers only saving here
  // "Always ask" is the opposite of Firefox's "Do this automatically"
  const rc = $("rememberChoice"), ask = doc.createXULElement("checkbox"); ask.id = "m-ask"; ask.className = "m"; ask.setAttribute("label", "Always ask before opening this type of file"); ask.setAttribute("accesskey", "w"); $("container").append(ask);
  ask.checked = !rc.checked; if (rc.hidden || $("open").disabled) { ask.checked = true; ask.disabled = true; }
  ask.addEventListener("command", () => { rc.checked = !ask.checked; });
  // no program for this kind of file yet: choosing "Open" asks for one, as Open With does
  $("mode").addEventListener("select", () => { if ($("open").selected && $("modeDeck").selectedIndex == 1 && !d.chosenApp) d.chooseApp(); });
  const b = t => dlg.getButton(t); b("extra2").hidden = false;      // not dlg.buttons = ...: that would hook every button up twice
  b("accept").label = "OK"; b("accept").removeAttribute("accesskey"); b("cancel").label = "Cancel"; b("cancel").removeAttribute("accesskey"); b("extra2").label = "More Info"; b("extra2").accessKey = "M";
  doc.addEventListener("dialogextra2", ev => { ev.preventDefault(); start(["/usr/local/bin/paneless-help"], []); });
  const t = () => { if (doc.title != "File Download") doc.title = "File Download"; }; t(); new win.MutationObserver(t).observe(doc.documentElement, { attributes: true, attributeFilter: ["title"] });
  win.resizeTo(win.outerWidth - win.innerWidth + 435, win.outerHeight - win.innerHeight + 297); $("mode").focus();
}
/** every new download gets the progress window of IE 5 (dl.xhtml); what was in the list before (earlier or paused downloads) does not */
async function downloads(win) {
  const { Downloads } = ChromeUtils.importESModule("resource://gre/modules/Downloads.sys.mjs"), list = await Downloads.getList(Downloads.ALL), open = new Map(); let live = false;
  await list.addView({
    onDownloadAdded(d) {
      if (!live || d.succeeded || d.source?.url?.startsWith("about:")) return;
      if (ZONES.forbidden(d)) { ZONES.tell(); list.remove(d).catch(e => err("download", e)); d.finalize(true).catch(() => {}); return; }      // Internet Options > Security: no downloads from this zone
      const tool = { download: d, show: null, cancel: () => d.cancel().then(() => d.removePartialData()).catch(e => err("cancel", e)), list: () => { const w = Services.wm.getMostRecentWindow("navigator:browser"); if (w) w.openTrustedLinkIn("about:downloads", "window"); } }; tool.wrappedJSObject = tool; open.set(d, tool);
      const w = Services.wm.getMostRecentWindow("navigator:browser"); Services.ww.openWindow(w, BASE + "dl.xhtml", "_blank", "chrome,titlebar,dialog=yes,centerscreen,resizable=no,width=368,height=236", tool);
    },
    onDownloadChanged(d) { try { open.get(d)?.show?.(); } catch (e) { err("download", e); } },
    onDownloadRemoved(d) { open.delete(d); },
  }); live = true;
}
/** "Run this program / Open this file from its current location" keeps the file in the temporary folder, as IE 5 did, and not in My Documents.
 *  It is the one Windows programs have (C:\...\Temp): on the disk, not in memory like /tmp, and an installer sees an ordinary path of its own. */
function tempFolder() {
  const home = Services.dirsvc.get("Home", Ci.nsIFile).path; let t = file(home + "/.wine/drive_c/windows/temp");
  if (!t.exists()) { t = file(home + "/.cache/paneless/temp"); if (!t.exists()) t.create(Ci.nsIFile.DIRECTORY_TYPE, 0o700); }
  try { Services.dirsvc.undefine("TmpD"); } catch (e) {} Services.dirsvc.set("TmpD", t);
  Services.prefs.getDefaultBranch("").setBoolPref("browser.download.start_downloads_in_tmp_dir", true); Services.prefs.getDefaultBranch("").setBoolPref("browser.helperApps.deleteTempFileOnExit", true);
}
let watching = false;
/** message boxes carry the program's name, as everywhere in Windows; what is asked and what the buttons do is not touched */
function messageBox(win, doc) {
  const plain = /^(alert|confirm|confirmation|prompt|error|warning|information|firefox|mozilla firefox)?$/i;
  const fix = () => { const t = doc.title.trim(), n = plain.test(t) ? "Microsoft Internet Explorer" : t.replace(/\b(Mozilla )?Firefox\b/g, "Internet Explorer"); if (n != doc.title) doc.title = n; };
  fix(); new win.MutationObserver(fix).observe(doc.documentElement, { attributes: true, attributeFilter: ["title"] });
  // inside a page's window Firefox measured the box before our letters and margins were there: measure again. As wide as the text, at most 5/8 of the screen (user32)
  const box = win.browsingContext.embedderElement, grid = doc.getElementById("dialogGrid"), root = doc.documentElement; if (!box || !grid) return;
  const outer = box.documentGlobal, frame = box.closest(".dialogBox"), set = (e, k, v) => { if (e.style.getPropertyValue(k) != v || !e.style.getPropertyPriority(k)) e.style.setProperty(k, v, "important"); };
  // the X of the caption: Cancel, as Esc
  if (frame && !frame.querySelector(":scope > .paneless-x")) { const x = box.ownerDocument.createElementNS("http://www.w3.org/1999/xhtml", "button"); x.className = "paneless-x"; x.tabIndex = -1; x.addEventListener("click", () => doc.getElementById("commonDialog").cancelDialog()); frame.append(x); win.addEventListener("unload", () => x.remove(), { once: true }); }
  const strip = root.hasAttribute("neediconheader") ? 22 : 0;                       // the line with the name of the site, below the buttons
  const mo = new win.MutationObserver(() => refit());                                // Firefox writes its own size into the frame now and then
  const refit = () => { try { fit(); } finally { mo.takeRecords(); } };              // what fit() writes itself must not call it again
  const fit = () => {
    set(root, "--paneless-scroll", "hidden");                                            // a scroll bar would make the lines wrap that are measured here
    const room = Math.max(280, (box.closest(".dialogStack")?.clientWidth || outer.innerWidth) - 40), most = Math.min(Math.round(outer.screen.availWidth * 5 / 8), room);
    set(root, "--paneless-most", most - 22 + "px"); const buttons = [...win.document.getElementById("commonDialog").shadowRoot.querySelectorAll("button")].filter(b => !b.hidden).length;
    const w = Math.min(most, Math.max(230, buttons * 81 + 16, Math.ceil(grid.getBoundingClientRect().width) + 22)) + "px"; for (const k of ["width", "min-width"]) set(box, k, w);
    if (frame) { set(frame, "min-width", "0"); set(frame, "width", "max-content"); }
    let h = Math.ceil(grid.scrollTop + Math.max(grid.getBoundingClientRect().top, ...[...grid.querySelectorAll(".dialogRow:not([hidden])")].filter(r => !strip || r.id != "titleContainer").map(r => r.getBoundingClientRect().bottom)) + 17 + 23 + 11 + strip);
    if (h < 80) return; h = Math.min(h, outer.innerHeight - 200);                     // a very long text scrolls, the buttons always stay in sight
    const high = () => { for (const k of ["height", "min-height"]) set(box, k, h + "px"); }; high();
    const more = grid.scrollHeight - grid.clientHeight; if (more > 0) { h = Math.min(h + more, outer.innerHeight - 200); high(); }   // margins at the end of the last line
    set(root, "--paneless-scroll", grid.scrollHeight > grid.clientHeight ? "auto" : "hidden"); if (frame) frame.style.minHeight = "";
  };
  refit(); const ro = new win.ResizeObserver(refit); for (const r of grid.querySelectorAll(".dialogRow")) ro.observe(r); mo.observe(box, { attributes: true, attributeFilter: ["style"] }); win.setTimeout(refit, 0);
}

/** What File > Page Setup set (page.js) holds for every printer, as in IE 5. Firefox by itself takes only header and footer from the general settings
 *  and margins, direction and paper from what it kept for each printer; the Print box opens with ours and may change them for one job. */
function pageSetup(win) {
  const U = win.PrintUtils, get = U.getPrintSettings, P = Services.prefs, str = k => P.getStringPref("print.print_" + k, ""), n = k => { const v = parseFloat(str(k)); return v >= 0 ? v : null; };
  U.getPrintSettings = function (...a) {
    const s = get.apply(this, a);
    try {
      for (const e of ["Left", "Right", "Top", "Bottom"]) { const v = n("margin_" + e.toLowerCase()); if (v !== null) s["margin" + e] = v; }
      for (const [k, p] of [["header", "headerStr"], ["footer", "footerStr"]]) for (const e of ["Left", "Center", "Right"]) s[p + e] = str(k + e.toLowerCase());
      if (P.prefHasUserValue("print.print_orientation")) s.orientation = P.getIntPref("print.print_orientation") ? 1 : 0;
      if (P.prefHasUserValue("print.print_paper_id") && n("paper_width") && n("paper_height")) { s.paperSizeUnit = 0; s.paperId = str("paper_id"); s.paperWidth = n("paper_width"); s.paperHeight = n("paper_height"); }
    } catch (e) { err("Page Setup", e); }
    return s;
  };
}

export function begin(dir, own) {
  if (handle) return;
  const uri = p => Services.io.newFileURI(file(p)).spec, list = [["content", "paneless-oe", uri("/usr/share/paneless/oe")]];      // the Windows 2000 controls
  handle = [own]; if (file("/usr/share/paneless/oe/skin").exists()) handle[1] = Cc["@mozilla.org/addons/addon-manager-startup;1"].getService(Ci.amIAddonManagerStartup).registerChrome(Services.io.newFileURI(file(dir + "/chrome.manifest")), list);
  try { L10nRegistry.getInstance().registerSources([new L10nFileSource("paneless-ie5", "app", ["en-US"], BASE + "l10n/{locale}/")]); } catch (e) { err("name", e); }
  // error pages run in the web processes: a user style sheet for them (plain address test inside the sheet)
  try { const sss = Cc["@mozilla.org/content/style-sheet-service;1"].getService(Ci.nsIStyleSheetService), u = Services.io.newURI(BASE + "skin/errors.css"); sss.loadAndRegisterSheet(u, sss.USER_SHEET); sss.loadAndRegisterSheet(Services.io.newURI(BASE + "skin/forms.css"), sss.USER_SHEET); sss.loadAndRegisterSheet(Services.io.newURI(BASE + "skin/media.css"), sss.USER_SHEET); sss.loadAndRegisterSheet(Services.io.newURI(BASE + "skin/lists.css"), sss.AUTHOR_SHEET); sss.loadAndRegisterSheet(Services.io.newURI(BASE + "skin/sliders.css"), sss.AUTHOR_SHEET); sss.loadAndRegisterSheet(Services.io.newURI(pageSheet()), sss.USER_SHEET); } catch (e) { err("errors.css", e); }
  // scroll bars of the pages (Outlook Express has the same sheet): only an agent sheet reaches their parts
  try { const sss = Cc["@mozilla.org/content/style-sheet-service;1"].getService(Ci.nsIStyleSheetService); for (const s of [OES, BASE + "skin/"]) sss.loadAndRegisterSheet(Services.io.newURI(s + "scrollbars.css"), sss.AGENT_SHEET); } catch (e) { err("scroll bars", e); }
  try {
    const js = file("/usr/share/paneless/oe/live.sys.mjs"); LIVE = ChromeUtils.importESModule("chrome://paneless-oe/content/live.sys.mjs?" + js.lastModifiedTime);
    look = LIVE.follow({ manifest: dir + "/chrome.manifest", parts: [["ie5", "paneless-ie5", dir], ["oe", "paneless-oe", "/usr/share/paneless/oe"]], chrome: true, pages: ["http", "https", "file", "ftp"], sheets: uri => SHEETS.filter(([re]) => re.test(uri)).map(([, url]) => url),
      service: [...["errors", "forms", "media"].map(n => [BASE + "skin/" + n + ".css", "USER_SHEET"]), ...["lists", "sliders"].map(n => [BASE + "skin/" + n + ".css", "AUTHOR_SHEET"]), [OES + "scrollbars.css", "AGENT_SHEET"], [BASE + "skin/scrollbars.css", "AGENT_SHEET"]] });
  } catch (e) { err("Control Panel", e); }
  // the bar above a PDF page: the actor looks at the document's principal, so only Firefox's own viewer is dressed.
  // It has no part in the main process and takes no messages, so there is nothing in it a bad page could talk to (that is what the "safe" word below declares)
  try { ChromeUtils.registerWindowActor("PanelessPdf", { child: { esModuleURI: BASE + "pdf.sys.mjs", events: { DOMContentLoaded: {} } }, allFrames: true, messageManagerGroups: ["browsers"], safeForUntrustedWebProcess: true }); } catch (e) { err("PDF bar", e); }
  try { ChromeUtils.registerWindowActor("PanelessScroll", { child: { esModuleURI: BASE + "scroll.sys.mjs", events: { DOMContentLoaded: {}, pageshow: {}, resize: {} } }, messageManagerGroups: ["browsers"], safeForUntrustedWebProcess: true }); } catch (e) { err("scroll bar", e); }
  try { ChromeUtils.registerWindowActor("PanelessBoxes", { child: { esModuleURI: BASE + "boxes.sys.mjs", events: { DOMContentLoaded: {}, pageshow: {}, load: { capture: true } } }, allFrames: true, messageManagerGroups: ["browsers"], safeForUntrustedWebProcess: true }); } catch (e) { err("check boxes", e); }
  try { const m = BASE + "errors.sys.mjs"; ChromeUtils.registerWindowActor("PanelessErrors", { parent: { esModuleURI: m }, child: { esModuleURI: m, events: { error: { capture: true } } }, allFrames: true, messageManagerGroups: ["browsers"], matches: ["http://*/*", "https://*/*", "file:///*"], safeForUntrustedWebProcess: true }); } catch (e) { err("script errors", e); }
  // the up/down buttons of time fields: also without a part in the main process
  try { ChromeUtils.registerWindowActor("PanelessDates", { child: { esModuleURI: BASE + "dates.sys.mjs?" + file(dir + "/dates.sys.mjs").lastModifiedTime, events: { mousedown: { mozSystemGroup: true }, mouseup: { mozSystemGroup: true, capture: true }, mouseout: { mozSystemGroup: true } } }, allFrames: true, messageManagerGroups: ["browsers"], safeForUntrustedWebProcess: true }); } catch (e) { err("time fields", e); }
  try { handle.push(DATES.colors()); } catch (e) { err("Color", e); }
  try { ZONES.begin(); } catch (e) { err("zones", e); }
  try { tempFolder(); } catch (e) { err("temporary folder", e); }
  // the user may change these; they are Firefox's own switches
  const d = Services.prefs.getDefaultBranch("");
  d.setBoolPref("dom.forms.datetime.timepicker", false);                  // a time has up/down buttons, no list; a date with a time has the calendar
  d.setBoolPref("print.prefer_system_dialog", true);                      // the Windows 2000 Print dialog instead of the print page
  // what IE 5 prints when Page Setup was never opened (strings 8403 and 8404 of shdoclc.dll): title and "Page 1 of 3" above, address and date below
  for (const [k, v] of Object.entries({ headerleft: "&T", headercenter: "", headerright: "Page &PT", footerleft: "&U", footercenter: "", footerright: "&D", margin_left: "0.75", margin_right: "0.75", margin_top: "0.75", margin_bottom: "0.75" })) d.setStringPref("print.print_" + k, v);
  d.setBoolPref("browser.download.always_ask_before_handling_new_types", true);      // "File Download": open or save, as in IE 5
  d.setBoolPref("browser.download.alwaysOpenPanel", false); d.setBoolPref("browser.download.useDownloadDir", false);      // Save asks where, as in IE 5
  d.setBoolPref("browser.urlbar.suggest.openpage", false); d.setBoolPref("browser.urlbar.suggest.engines", false);
  d.setIntPref("pdfjs.featuresNotificationImpressionLimit", 0);              // no "PDFs just got easier" advertisement above the page
  d.setStringPref("browser.bookmarks.defaultLocation", "menu");             // Add to Favorites saves into Favorites itself, not into Links
  // the fixed folders carry the names of Internet Explorer: Firefox's own list of words with these few replaced, so a new word of a later Firefox is never missing
  try {
    const words = { BookmarksMenuFolderTitle: "Favorites", BookmarksToolbarFolderTitle: "Links", OtherBookmarksFolderTitle: "Other Favorites", MobileBookmarksFolderTitle: "Mobile Favorites", OrganizerQueryAllBookmarks: "All Favorites" };
    const url = "chrome://places/locale/places.properties", t = readText(url).replace(/^(\w+)=.*$/gm, (l, k) => Object.hasOwn(words, k) ? k + "=" + words[k] : l);
    handle.push(Cc["@mozilla.org/addons/addon-manager-startup;1"].getService(Ci.amIAddonManagerStartup).registerChrome(Services.io.newFileURI(file(dir + "/chrome.manifest")), [["override", url, "data:text/plain;charset=utf-8," + encodeURIComponent(t)]]));
  } catch (e) { err("folder names", e); }
  const watch = { observe(s, topic) { try { if (topic == "browser-delayed-startup-finished") { keysAndTabs(s); menus(s); contextMenu(s); padlock(s); names(s); bars(s); letters(s); paths(s); MORE.begin(s); ZONES.follow(s); ASK.follow(s); if (s.PrintUtils?.getPrintSettings) pageSetup(s); if (!watching) { watching = true; downloads(s).catch(e => err("downloads", e)); } } else ready(s); } catch (e) { err(topic, e); } } };
  Services.obs.addObserver(watch, "chrome-document-interactive"); Services.obs.addObserver(watch, "content-document-interactive"); Services.obs.addObserver(watch, "browser-delayed-startup-finished");
}
