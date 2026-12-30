// ---- 4. Internet Options (inetcpl/): the browser side of the paneless-inetcpl dialog.
//
// The dialog (paneless-inetcpl) never writes into the Firefox profile. Firefox applies every change itself
// through its own services, so prefs.js, places.sqlite and logins.db are only ever written by Firefox:
//   browser running  dialog -> Unix socket $XDG_RUNTIME_DIR/paneless-ie-<profile>.sock (0600, one JSON line each way)
//   browser closed   dialog -> ~/.config/paneless/internet-options.pending.json, applied here at the next start
//                    (deleting history, forms or passwords starts a short headless run: PANELESS_IE_WORKER=1)
// Only the settings in ALLOW can be changed, each with its own value check. Nothing about certificates, TLS,
// safe browsing, the sandbox, add-on signing or updates is in the list, so the dialog cannot weaken them.
// Not for the other programs that run in a Firefox window and profile of their own (discordwin/ sets PANELESS_APP).
if (!Services.env.get("PANELESS_APP")) try { (function () {
  "use strict";
  const Cc = Components.classes, Ci = Components.interfaces;
  const env = k => Services.env.get(k);
  const PB = Services.prefs;
  Components.utils.importGlobalProperties(["TextEncoder", "TextDecoder"]);
  const load = (name, ...urls) => {
    for (const u of urls) {
      try { const m = ChromeUtils.importESModule(u); if (m[name]) return m[name]; } catch (e) { /* moved: try the next path */ }
    }
    throw new Error("paneless: no module for " + name);
  };
  const file = path => { const f = Cc["@mozilla.org/file/local;1"].createInstance(Ci.nsIFile); f.initWithPath(path); return f; };
  const prof = () => Services.dirsvc.get("ProfD", Ci.nsIFile);
  const CONF = (env("XDG_CONFIG_HOME") || env("HOME") + "/.config") + "/paneless";
  const PENDING = CONF + "/internet-options.pending.json";
  const DEFAULTS = CONF + "/internet-options.defaults.json";
  const DIALOG = "/usr/local/bin/paneless-inetcpl";
  const WORKER = env("PANELESS_IE_WORKER") === "1";

  // ---- what may be changed, and to what
  const bool = v => typeof v === "boolean";
  const int = (lo, hi) => v => Number.isInteger(v) && v >= lo && v <= hi;
  const one = (...a) => v => a.includes(v);
  const text = n => v => typeof v === "string" && v.length <= n && !/[\x00-\x1f\x7f]/.test(v);
  const color = v => typeof v === "string" && /^#[0-9a-f]{6}$/i.test(v);
  const colorOrNone = v => v === "" || color(v);
  const host = v => typeof v === "string" && v.length <= 253 && /^[A-Za-z0-9._:\[\]-]*$/.test(v);
  const url = (...schemes) => v => {
    if (!text(2048)(v)) return false;
    try { return schemes.includes(Services.io.newURI(v).scheme + ":"); } catch (e) { return false; }
  };
  const homepage = v => v === "about:blank" || v === "about:home" || (typeof v === "string" && v.length <= 4096 &&
    v.split("|").every(url("http:", "https:", "file:", "ftp:")));
  const ALLOW = {
    "browser.startup.homepage": homepage,
    // Temporary Internet files
    "browser.cache.check_doc_frequency": int(0, 3),
    "browser.cache.disk.capacity": int(1024, 32 * 1024 * 1024),
    "browser.cache.disk.smart_size.enabled": bool,
    "browser.cache.disk.parent_directory": v => typeof v === "string" && /^\/.{1,1000}$/.test(v) && !/[\x00-\x1f]/.test(v),
    "browser.cache.disk_cache_ssl": bool,
    // colours, fonts, languages, accessibility
    "browser.display.foreground_color": color,
    "browser.display.background_color": color,
    "browser.anchor_color": color,
    "browser.visited_color": color,
    "browser.display.document_color_use": int(0, 2),
    "browser.display.use_document_fonts": int(0, 1),
    "intl.accept_languages": v => typeof v === "string" && /^([A-Za-z]{2,8}(-[A-Za-z0-9]{1,8})*)(, ?[A-Za-z]{2,8}(-[A-Za-z0-9]{1,8})*){0,40}$/.test(v),
    "paneless.ie.hover_color": colorOrNone,
    "paneless.ie.underline": one("always", "hover", "never"),
    "paneless.ie.ignore_sizes": bool,
    "paneless.ie.user_sheet": v => v === "" || (typeof v === "string" && /^\/.{1,1000}\.css$/i.test(v) && !/[\x00-\x1f]/.test(v)),
    "paneless.ie.history_days": int(-1, 999),              // -1: keep everything (nothing set in the dialog yet)
    "paneless.ie.go_button": bool,
    "paneless.ie.check_default": bool,
    // AutoComplete
    "browser.urlbar.autoFill": bool,
    "browser.urlbar.suggest.history": bool,
    "browser.formfill.enable": bool,
    "signon.rememberSignons": bool,
    "signon.autofillForms": bool,
    // LAN settings
    "network.proxy.type": one(0, 1, 2, 4, 5),
    "network.proxy.autoconfig_url": v => v === "" || url("http:", "https:", "file:")(v),
    "network.proxy.http": host, "network.proxy.http_port": int(0, 65535),
    "network.proxy.ssl": host, "network.proxy.ssl_port": int(0, 65535),
    "network.proxy.socks": host, "network.proxy.socks_port": int(0, 65535),
    "network.proxy.share_proxy_settings": bool,
    "network.proxy.no_proxies_on": v => typeof v === "string" && v.length <= 4096 && /^[A-Za-z0-9._:\/<>\[\], -]*$/.test(v),
    // Advanced
    "general.smoothScroll": bool,
    "keyword.enabled": bool,
    "permissions.default.image": one(1, 2),
    "browser.display.show_image_placeholders": bool,
    "image.animation_mode": one("normal", "none"),
    "media.autoplay.default": one(1, 5),                 // never 0: Firefox's own default blocks audible autoplay
    "media.volume_scale": one("0.0", "1.0"),
    "print.print_bgcolor": bool,
    "print.print_bgimages": bool,
    "browser.link.open_newwindow.override.external": one(1, 2, 3),
    "browser.download.alwaysOpenPanel": bool,
    "network.http.version": one("1.0", "1.1"),
    "network.http.proxy.version": one("1.0", "1.1"),
  };
  const FONT = [
    [/^font\.default\.[A-Za-z-]{2,20}$/, one("serif", "sans-serif")],
    [/^font\.name\.(serif|sans-serif|monospace)\.[A-Za-z-]{2,20}$/, text(120)],
    [/^font\.size\.(variable|monospace)\.[A-Za-z-]{2,20}$/, int(6, 72)],
  ];
  // Virtual: several Firefox prefs that only make sense together (see emptyOnExit)
  const VIRTUAL = { "@empty_cache_on_exit": bool };
  const checkFor = name => {
    if (Object.hasOwn(ALLOW, name)) return ALLOW[name];
    if (Object.hasOwn(VIRTUAL, name)) return VIRTUAL[name];
    const f = FONT.find(([re]) => re.test(name));
    return f ? f[1] : null;
  };

  // ---- reading and writing prefs
  function read(branch, name) {
    try {
      // "und" = follow the system language: report the list that is really sent
      if (name === "intl.accept_languages" && !PB.prefHasUserValue(name)) return Services.locale.acceptLanguages;
      switch (PB.getPrefType(name)) {
        case PB.PREF_BOOL: return branch.getBoolPref(name);
        case PB.PREF_INT: return branch.getIntPref(name);
        case PB.PREF_STRING:
          // intl.accept_languages and the font names have localised defaults
          if (!PB.prefHasUserValue(name)) {
            try { const v = branch.getComplexValue(name, Ci.nsIPrefLocalizedString).data; if (v) return v; } catch (e) { /* plain */ }
          }
          return branch.getStringPref(name);
      }
    } catch (e) { /* no default value */ }
    return null;
  }
  const SHUT = "privacy.clearOnShutdown_v2.";
  const SHUT_ALL = ["cache", "cookiesAndStorage", "browsingHistoryAndDownloads", "formdata", "siteSettings"];
  // "Empty Temporary Internet Files folder when browser is closed" = clear on shutdown, cache only. Anything the
  // user already chose on Firefox's own settings page stays as it is.
  function emptyOnExit(v) {
    const ON = "privacy.sanitize.sanitizeOnShutdown";
    const is = PB.getBoolPref(ON, false);
    if (v === undefined) return is && PB.getBoolPref(SHUT + "cache", false);
    if (v) {
      if (!is) for (const c of SHUT_ALL) PB.setBoolPref(SHUT + c, false);
      PB.setBoolPref(SHUT + "cache", true);
      PB.setBoolPref("privacy.sanitize.clearOnShutdown.hasMigratedToNewPrefs3", true);  // keep the old prefs from overriding these
      PB.setBoolPref(ON, true);
    } else if (is) {
      PB.setBoolPref(SHUT + "cache", false);
      if (!SHUT_ALL.some(c => PB.getBoolPref(SHUT + c, false))) {
        PB.clearUserPref(ON);
        for (const c of SHUT_ALL) PB.clearUserPref(SHUT + c);
      }
    }
    return v;
  }
  function getPrefs(names) {
    const out = {};
    for (const n of names) {
      if (typeof n !== "string" || !checkFor(n)) continue;
      out[n] = n === "@empty_cache_on_exit" ? emptyOnExit() : read(PB, n);
    }
    return out;
  }
  function setPrefs(o) {
    const bad = [];
    for (const [n, v] of Object.entries(o || {})) {
      const ok = checkFor(n);
      if (!ok || (v !== null && !ok(v)) || (v === null && PB.prefIsLocked(n))) { bad.push(n); continue; }
      if (PB.prefIsLocked(n)) { bad.push(n); continue; }
      if (n === "@empty_cache_on_exit") emptyOnExit(!!v);
      else if (v === null) PB.clearUserPref(n);
      else if (typeof v === "boolean") PB.setBoolPref(n, v);
      else if (typeof v === "number") PB.setIntPref(n, v);
      else PB.setStringPref(n, v);
    }
    PB.savePrefFile(null);
    return bad;
  }

  // ---- deleting (the dialog has already asked)
  const Places = () => load("PlacesUtils", "resource://gre/modules/PlacesUtils.sys.mjs", "moz-src:///toolkit/components/places/PlacesUtils.sys.mjs");
  const Forms = () => load("FormHistory", "resource://gre/modules/FormHistory.sys.mjs", "moz-src:///toolkit/components/satchel/FormHistory.sys.mjs");
  const clearData = flags => new Promise(res => Services.clearData.deleteData(flags, { onDataDeleted: failed => res(failed) }));
  const DELETE = {
    async cache() {
      const S = Ci.nsIClearDataService;
      const failed = await clearData(S.CLEAR_NETWORK_CACHE | S.CLEAR_IMAGE_CACHE | S.CLEAR_CSS_CACHE | S.CLEAR_JS_CACHE);
      if (failed) throw new Error("cache");
    },
    async history() {
      await Places().history.clear();
      await Forms().update({ op: "remove", fieldname: "searchbar-history" });   // words typed in the Address bar
    },
    async forms() { await Forms().update({ op: "remove" }); },
    async passwords() { await Services.logins.initializationPromise; await Services.logins.removeAllUserFacingLoginsAsync(); },
  };
  async function doDelete(what) {
    const failed = [];
    for (const w of what || []) {
      if (!Object.hasOwn(DELETE, w)) { failed.push(w); continue; }
      try { await DELETE[w](); } catch (e) { console.error("paneless: clear " + w, e); failed.push(w); }
    }
    return failed;
  }
  async function resetSearch() {
    const S = Services.search || load("SearchService", "moz-src:///toolkit/components/search/SearchService.sys.mjs",
                                     "resource://gre/modules/SearchService.sys.mjs");
    await (S.promiseInitialized ?? S.init?.());
    S.resetToAppDefaultEngine();
  }

  // "Days to keep pages in history": Firefox has no such setting any more, so older visits are removed here
  // at startup and once a day. 0 keeps today only, as in IE5. Does nothing until the dialog has set a number.
  async function pruneHistory() {
    const days = PB.getIntPref("paneless.ie.history_days", -1);
    if (days < 0) return;
    const d = new Date(); d.setHours(0, 0, 0, 0); d.setDate(d.getDate() - days);
    await Places().history.removeVisitsByFilter({ beginDate: new Date(0), endDate: d });
  }

  // ---- colours, link underlining, "ignore font sizes" and the user style sheet: a user style sheet, so page
  // authors' own styles still win except where IE5 overrides them too. Web pages only, never the browser's windows.
  // (Firefox itself uses its colour prefs only while it ignores the colours of pages; the dialog sets those too.)
  let sheet = null;
  const COLORS = [["html", "color", "browser.display.foreground_color"], ["html", "background-color", "browser.display.background_color"],
                  [":link", "color", "browser.anchor_color"], [":visited", "color", "browser.visited_color"]];
  function readText(f, max) {
    if (!f.exists() || f.isDirectory() || f.fileSize > max) return "";
    const fis = Cc["@mozilla.org/network/file-input-stream;1"].createInstance(Ci.nsIFileInputStream);
    fis.init(f, -1, 0, 0);
    const c = Cc["@mozilla.org/intl/converter-input-stream;1"].createInstance(Ci.nsIConverterInputStream);
    c.init(fis, "UTF-8", 0, 0xFFFD);
    let s = "", b = {};
    while (c.readString(65536, b)) s += b.value;
    c.close();
    return s;
  }
  function restyle() {
    const sss = Cc["@mozilla.org/content/style-sheet-service;1"].getService(Ci.nsIStyleSheetService);
    let css = "";
    const own = n => (PB.prefHasUserValue(n) && color(PB.getStringPref(n, "")) ? PB.getStringPref(n) : null);
    for (const [sel, prop, n] of COLORS) if (own(n)) css += `${sel} { ${prop}: ${own(n)}; }\n`;
    const u = PB.getStringPref("paneless.ie.underline", "always");
    if (u !== "always") css += ":any-link { text-decoration-line: none; }\n";
    if (u === "hover") css += ":any-link:hover { text-decoration-line: underline; }\n";
    const h = PB.getStringPref("paneless.ie.hover_color", "");
    if (color(h)) css += `:any-link:hover { color: ${h}; }\n`;
    if (PB.getBoolPref("paneless.ie.ignore_sizes", false)) css += "* { font-size: inherit !important; }\n";
    const f = PB.getStringPref("paneless.ie.user_sheet", "");
    if (f && ALLOW["paneless.ie.user_sheet"](f)) {
      try { css += readText(file(f), 512 * 1024); } catch (e) { console.error("paneless: style sheet", e); }
    }
    const old = sheet;
    sheet = css && Services.io.newURI("data:text/css;charset=utf-8," + encodeURIComponent(
      '@-moz-document url-prefix("http:"), url-prefix("https:"), url-prefix("file:"), url-prefix("ftp:") {\n' + css + "\n}\n"));
    if (old && (!sheet || !old.equals(sheet)) && sss.sheetRegistered(old, sss.USER_SHEET)) sss.unregisterSheet(old, sss.USER_SHEET);
    if (sheet && !sss.sheetRegistered(sheet, sss.USER_SHEET)) sss.loadAndRegisterSheet(sheet, sss.USER_SHEET);
  }

  // ---- files shared with the dialog
  function writeJSON(path, o) {
    const s = JSON.stringify(o, null, 1) + "\n";
    const f = file(path), dir = f.parent;
    if (!dir.exists()) dir.create(Ci.nsIFile.DIRECTORY_TYPE, 0o700);
    if (f.exists() && readText(f, 1 << 20) === s) return;
    const out = Cc["@mozilla.org/network/atomic-file-output-stream;1"].createInstance(Ci.nsIFileOutputStream);
    out.init(f, 0x02 | 0x08 | 0x20, 0o600, 0);
    const c = Cc["@mozilla.org/intl/converter-output-stream;1"].createInstance(Ci.nsIConverterOutputStream);
    c.init(out, "UTF-8"); c.writeString(s); c.flush();
    out.QueryInterface(Ci.nsISafeOutputStream).finish();
  }
  function takePending() {
    const f = file(PENDING);
    if (!f.exists()) return null;
    const p = JSON.parse(readText(f, 1 << 20));
    if (p.profile && p.profile !== prof().path) return null;   // meant for another profile
    return p;
  }
  const dropPending = () => { try { file(PENDING).remove(false); } catch (e) { /* already gone */ } };

  // ---- the socket
  let server = null, sockFile = null;
  async function handle(rq) {
    switch (rq.op) {
      case "get": return { ok: true, prefs: getPrefs(rq.names || []), profile: prof().path };
      case "set": { const bad = setPrefs(rq.prefs); return { ok: !bad.length, bad }; }
      case "delete": { const failed = await doDelete(rq.what); return { ok: !failed.length, failed }; }
      case "reset-search": await resetSearch(); return { ok: true };
      case "prune": await pruneHistory(); return { ok: true };
    }
    return { ok: false, error: "unknown request" };
  }
  function serve() {
    const dir = env("XDG_RUNTIME_DIR");
    if (!dir) return;                                        // no private directory, no socket: changes wait for the next start
    sockFile = file(dir); sockFile.append("paneless-ie-" + prof().leafName + ".sock");
    if (sockFile.exists()) sockFile.remove(false);           // left by a crash: the profile lock says we are alone
    server = Cc["@mozilla.org/network/server-socket;1"].createInstance(Ci.nsIServerSocket);
    server.initWithFilename(sockFile, 0o600, 4);
    server.asyncListen({
      onStopListening() {},
      onSocketAccepted(_s, t) {
        const input = t.openInputStream(0, 0, 0).QueryInterface(Ci.nsIAsyncInputStream);
        const output = t.openOutputStream(Ci.nsITransport.OPEN_BLOCKING, 0, 0);
        const bin = Cc["@mozilla.org/binaryinputstream;1"].createInstance(Ci.nsIBinaryInputStream);
        bin.setInputStream(input);
        let buf = "";
        const reply = o => {
          try {
            const b = new TextEncoder().encode(JSON.stringify(o) + "\n");
            const bo = Cc["@mozilla.org/binaryoutputstream;1"].createInstance(Ci.nsIBinaryOutputStream);
            bo.setOutputStream(output); bo.writeByteArray([...b]); bo.flush();
          } catch (e) { console.error("paneless: internet options", e); }
        };
        const wait = () => input.asyncWait({
          onInputStreamReady() {
            try {
              const n = input.available();
              buf += bin.readBytes(n);
            } catch (e) { t.close(0); return; }              // closed by the dialog
            if (buf.length > 1 << 20) { t.close(0); return; }
            let i;
            while ((i = buf.indexOf("\n")) >= 0) {
              const line = buf.slice(0, i); buf = buf.slice(i + 1);
              let rq = null;
              try { rq = JSON.parse(new TextDecoder().decode(Uint8Array.from(line, c => c.charCodeAt(0)))); } catch (e) { /* below */ }
              if (!rq || typeof rq !== "object") { reply({ ok: false, error: "bad request" }); continue; }
              handle(rq).then(reply, e => { console.error("paneless:", e); reply({ ok: false, error: String(e) }); });
            }
            wait();
          },
        }, 0, 0, Services.tm.mainThread);
        wait();
      },
    });
  }
  function stopServing() {
    try { server?.close(); } catch (e) { /* closing anyway */ }
    try { sockFile?.remove(false); } catch (e) { /* gone */ }
    server = null;
  }

  // ---- Tools > Internet Options...
  function openDialog(win) {
    const Subprocess = load("Subprocess", "resource://gre/modules/Subprocess.sys.mjs");
    let here = "";
    try { here = win.gBrowser.selectedBrowser.currentURI.spec; } catch (e) { /* no page */ }
    Subprocess.call({ command: DIALOG, arguments: ["--from-ie"], environmentAppend: true, stderr: "ignore",
                      environment: { PANELESS_IE_URL: here } })
      .catch(e => { console.error("paneless:", e); win.openPreferences(); });
  }
  function setupWindow(win) {
    const doc = win.document;
    if (doc.documentElement.getAttribute("windowtype") !== "navigator:browser" || doc.getElementById("paneless-internet-options")) return;
    const tools = doc.getElementById("menu_ToolsPopup");
    if (tools) {
      const sep = doc.createXULElement("menuseparator"); sep.id = "paneless-internet-options-separator";
      const mi = doc.createXULElement("menuitem");
      mi.id = "paneless-internet-options";
      mi.setAttribute("label", "Internet Options...");
      mi.setAttribute("accesskey", "O");
      mi.addEventListener("command", () => openDialog(win));
      tools.append(sep, mi);
    }
    const old = doc.getElementById("menu_preferences");      // Edit > Settings: IE5 has no such item
    if (old && tools) {
      const prev = old.previousElementSibling;
      old.hidden = true;
      if (prev && prev.localName === "menuseparator" && !old.nextElementSibling) prev.hidden = true;
    }
    const fxview = doc.getElementById("menu_openFirefoxView");
    if (fxview) fxview.hidden = true;                        // browser.tabs.firefox-view is off in paneless.cfg
    showGo(win);
  }
  function showGo(win) {
    const go = win.document.getElementById("paneless-go-button");
    if (go) go.hidden = !PB.getBoolPref("paneless.ie.go_button", true);
  }
  const eachWindow = cb => { for (const w of Services.wm.getEnumerator("navigator:browser")) { try { cb(w); } catch (e) { console.error(e); } } };

  // Programs > "should check to see whether it is the default browser": our own Win2K question, not Firefox's
  function checkDefault() {
    if (!PB.getBoolPref("paneless.ie.check_default", false)) return;
    try {
      const sh = Cc["@mozilla.org/browser/shell-service;1"].getService(Ci.nsIShellService);
      if (sh.isDefaultBrowser(false)) return;
      const Subprocess = load("Subprocess", "resource://gre/modules/Subprocess.sys.mjs");
      Subprocess.call({ command: DIALOG, arguments: ["--ask-default"], stderr: "ignore" }).catch(() => {});
    } catch (e) { console.error("paneless:", e); }
  }

  // ---- startup
  const once = (topic, fn) => {
    const o = { observe(s) { Services.obs.removeObserver(o, topic); try { fn(s); } catch (e) { console.error("paneless " + topic + ":", e); } } };
    Services.obs.addObserver(o, topic);
  };
  const D = PB.getDefaultBranch("");
  D.setStringPref("paneless.ie.hover_color", "");
  D.setStringPref("paneless.ie.underline", "always");
  D.setBoolPref("paneless.ie.ignore_sizes", false);
  D.setStringPref("paneless.ie.user_sheet", "");
  D.setIntPref("paneless.ie.history_days", -1);
  // No "Open previous tabs?" bar, "Restore Session" page or Troubleshoot Mode question after an unclean exit (Ctrl+Shift+T
  // still brings the pages back), no "Close window and quit Firefox?" on Ctrl+Q, and no Firefox-branded messages:
  // the in-product message router (default browser, backup, sign-in, "what's new" and feature prompts) is off.
  D.setIntPref("browser.startup.couldRestoreSession.count", -1);
  D.setBoolPref("browser.sessionstore.resume_from_crash", false);
  D.setIntPref("toolkit.startup.max_resumed_crashes", -1);
  D.setBoolPref("browser.warnOnQuitShortcut", false);
  for (const id of ["onboarding", "cfr", "message-groups", "messaging-experiments"]) {
    D.setStringPref("browser.newtabpage.activity-stream.asrouter.providers." + id, JSON.stringify({ id, enabled: false }));
  }
  D.setBoolPref("paneless.ie.go_button", true);
  D.setBoolPref("paneless.ie.check_default", false);

  once("profile-after-change", () => {                       // user prefs are loaded, no window is open yet
    let p = null;
    try { p = takePending(); } catch (e) { console.error("paneless: pending settings", e); dropPending(); }
    if (p) {
      const bad = setPrefs(p.prefs);
      if (bad.length) console.error("paneless: not applied: " + bad);
      delete p.prefs;
      if (!p.delete?.length && !p.reset_search) dropPending();
      else pendingWork = p;
    }
    if (!WORKER) restyle();
  });
  let pendingWork = null;
  async function finishPending() {
    if (!pendingWork) return;
    const p = pendingWork; pendingWork = null;
    const failed = await doDelete(p.delete);
    if (p.reset_search) await resetSearch();
    if (!failed.length) dropPending();
  }
  if (WORKER) {
    // headless run started by the dialog while the browser is closed: do the work, open nothing, leave
    once("final-ui-startup", () => {
      let done = false;
      finishPending().catch(e => console.error("paneless:", e)).finally(() => { done = true; });
      Services.tm.spinEventLoopUntil("paneless-inetcpl worker", () => done);
      Services.startup.quit(Ci.nsIAppStartup.eForceQuit);
    });
    return;
  }
  once("final-ui-startup", () => {
    finishPending().catch(e => console.error("paneless:", e));
    serve();
    const styled = [...COLORS.map(c => c[2]), "paneless.ie.hover_color", "paneless.ie.underline", "paneless.ie.ignore_sizes", "paneless.ie.user_sheet"];
    for (const n of styled) PB.addObserver(n, restyle);
    PB.addObserver("paneless.ie.go_button", () => eachWindow(showGo));
    const defs = {};
    const def = PB.getDefaultBranch("");
    for (const n of Object.keys(ALLOW)) defs[n] = read(def, n);
    for (const l of ["ar", "x-armn", "x-beng", "zh-CN", "zh-TW", "x-cyrillic", "x-devanagari", "x-geor", "el", "x-gujr", "x-guru", "he",
                     "ja", "ko", "x-western", "x-tamil", "th", "x-unicode"]) {
      for (const n of ["font.default.", "font.name.serif.", "font.name.sans-serif.", "font.name.monospace.", "font.size.variable.", "font.size.monospace."]) defs[n + l] = read(def, n + l);
    }
    try { writeJSON(DEFAULTS, { profile: prof().path, prefs: defs }); } catch (e) { console.error("paneless:", e); }
  });
  for (const t of ["browser-window-before-show", "browser-delayed-startup-finished"]) {
    Services.obs.addObserver({ observe(w) { try { setupWindow(w); showGo(w); } catch (e) { console.error(e); } } }, t);
  }
  once("browser-delayed-startup-finished", () => {
    checkDefault();
    const timer = Cc["@mozilla.org/timer;1"].createInstance(Ci.nsITimer);
    const prune = () => pruneHistory().catch(e => console.error("paneless:", e));
    timer.initWithCallback(() => { prune(); timer.initWithCallback(prune, 24 * 3600 * 1000, Ci.nsITimer.TYPE_REPEATING_SLACK_LOW_PRIORITY); },
                           60 * 1000, Ci.nsITimer.TYPE_ONE_SHOT_LOW_PRIORITY);
    globalThis.__panelessHistoryTimer = timer;                 // keep it alive
  });
  Services.obs.addObserver({ observe: stopServing }, "quit-application");
})(); } catch (e) {
  console.error("paneless.cfg: Internet Options: " + e);
}
