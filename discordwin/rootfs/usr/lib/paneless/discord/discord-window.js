// PANELESS: the program window for Discord's web app (https://discord.com/app).
// Loaded by /usr/lib/firefox/paneless.cfg when PANELESS_APP=discord (set by /usr/local/bin/paneless-discord), in Firefox's own
// window code. It builds the frame: menu bar, status bar, title, permission boxes, links that open in Internet Explorer.
// It runs nothing inside Discord's page, reads nothing from it (no messages, cookies, tokens) and sends it nothing.
// The page is shown exactly as Discord serves it: no style sheet, font, colour, script or blocked part of ours reaches it.
// Only the frame has a look of its own: userChrome.css is attached to our window alone, never to a page.
/* global pref, lock, Services, Cc, Ci, ChromeUtils */
{
  const { classes: Cc, interfaces: Ci } = Components;
  const LIB = "/usr/lib/paneless/discord/", SHARE = "/usr/share/paneless/discord/";
  const START = Services.env.get("PANELESS_DISCORD_URL") || "https://discord.com/app";
  const TEST = START.startsWith("file:") || START.startsWith("http://127.0.0.1");   // test page only (tools/)
  const { Subprocess } = ChromeUtils.importESModule("resource://gre/modules/Subprocess.sys.mjs");
  const lazy = {};
  ChromeUtils.defineESModuleGetters(lazy, { SitePermissions: "resource:///modules/SitePermissions.sys.mjs", Downloads: "resource://gre/modules/Downloads.sys.mjs" });

  // ---------------------------------------------------------------- 1. settings
  const P = pref;
  P("browser.tabs.inTitlebar", 0);                       // marco draws the Windows 2000 title bar
  // /etc/firefox/policies sets Internet Explorer's home page in every profile: locked here, so ours has none
  lock("browser.startup.page", 0);
  lock("browser.startup.homepage", "about:blank");
  P("browser.newtabpage.enabled", false);
  P("browser.sessionstore.resume_from_crash", false);
  P("browser.sessionstore.max_tabs_undo", 0);
  P("browser.sessionstore.interval", 600000);            // fewer disk writes (battery)
  P("browser.link.open_newwindow", 3);                   // every new window passes through linkPolicy() below
  P("browser.link.open_newwindow.restriction", 0);
  P("browser.tabs.warnOnClose", false);
  P("browser.aboutwelcome.enabled", false);
  P("browser.shell.checkDefaultBrowser", false);
  P("browser.tabs.firefox-view", false);
  P("browser.tabs.groups.enabled", false);
  P("browser.tabs.hoverPreview.enabled", false);
  P("sidebar.revamp", false);
  P("sidebar.verticalTabs", false);
  P("browser.ml.enable", false);
  P("browser.ml.chat.enabled", false);
  P("browser.translations.enable", false);
  P("browser.theme.toolbar-theme", 1);
  P("toolkit.cosmeticAnimations.enabled", false);
  P("signon.rememberSignons", false);                    // this program never offers to keep the password
  P("signon.autofillForms", false);
  P("browser.formfill.enable", false);
  P("extensions.formautofill.addresses.enabled", false);
  P("extensions.formautofill.creditCards.enabled", false);
  P("extensions.getAddons.showPane", false);
  P("devtools.policy.disabled", true);                   // no "paste this in the console" tricks
  P("media.autoplay.default", 0);                        // incoming calls must ring
  P("alerts.useSystemBackend", true);                    // notices are Windows 2000 balloons by the clock
  P("dom.webnotifications.requireuserinteraction", true);
  P("permissions.default.geo", 2);
  P("privacy.webrtc.hideGlobalIndicator", true);         // our status bar shows it instead
  P("privacy.webrtc.legacyGlobalIndicator", false);
  P("privacy.webrtc.deviceGracePeriodTimeoutMs", 5000);  // Firefox: 1 hour. A new call asks again; one call asks once
  P("browser.download.useDownloadDir", false);           // always the Save As box
  P("browser.download.alwaysOpenPanel", false);
  P("browser.download.autohideButton", true);
  P("browser.download.manager.addToRecentDocs", true);
  P("dom.disable_open_during_load", true);
  P("full-screen-api.transition-duration.enter", "0 0");
  P("full-screen-api.transition-duration.leave", "0 0");
  P("app.normandy.enabled", false);
  P("app.shield.optoutstudies.enabled", false);
  P("messaging-system.rsexperimentloader.enabled", false);
  P("datareporting.policy.dataSubmissionEnabled", false);
  P("datareporting.healthreport.uploadEnabled", false);
  P("toolkit.telemetry.reportingpolicy.firstRun", false);
  P("browser.cache.disk.smart_size.enabled", false);           // pictures of a busy server would fill 1 GB
  P("browser.cache.disk.capacity", 102400);                    // KB
  P("extensions.pocket.enabled", false);
  P("network.captive-portal-service.enabled", false);
  P("browser.uiCustomization.state", JSON.stringify({
    placements: { "widget-overflow-fixed-list": [], "unified-extensions-area": [], "nav-bar": ["urlbar-container"],
      "toolbar-menubar": ["menubar-items"], "TabsToolbar": ["tabbrowser-tabs"], "vertical-tabs": [], "PersonalToolbar": [] },
    seen: [], dirtyAreaCache: ["nav-bar", "toolbar-menubar", "TabsToolbar", "PersonalToolbar"], currentVersion: 28, newElementCount: 0,
  }));
  P("paneless.discord.statusbar", true);
  P("paneless.discord.tray", false);                       // true: closing the window leaves an icon by the clock
  const getInt = (k, d) => Services.prefs.getIntPref(k, d), getBool = (k, d) => Services.prefs.getBoolPref(k, d);

  // ---------------------------------------------------------------- 2. the look of the frame
  // Not registered with the style sheet service (that would hand it to every page as well): attached to each window of ours.
  const uri = s => Services.io.newURI(s);
  const dressFrame = win => {
    try { win.windowUtils.loadSheet(uri("file://" + SHARE + "userChrome.css"), win.windowUtils.USER_SHEET); } catch (e) { console.error("Discord window: " + e); }
  };

  // ---------------------------------------------------------------- 3. helpers
  async function cleanEnv() {                            // what a program we start may see: not our own settings
    const env = {};
    for (const [k, v] of Object.entries(Subprocess.getEnvironment()))
      if (!/^(PANELESS_APP|PANELESS_DISCORD_URL|MOZ_|XRE_|SNAP)/.test(k)) env[k] = v;
    return env;
  }
  async function run(argv, wait = false, keep = null) {
    const proc = await Subprocess.call({ command: argv[0], arguments: argv.slice(1), environment: await cleanEnv(),
      environmentAppend: false, stderr: "ignore" });
    if (keep) keep(proc);
    if (!wait) return null;
    let out = "", s;
    while ((s = await proc.stdout.readString())) out += s;
    const { exitCode } = await proc.wait();
    return { exitCode, out };
  }
  const helper = (win, args, keep = null) =>
    run([LIB + "discord_dialogs.py", ...args, "--parent", String(Services.appinfo.processID)], true, keep);
  const openOutside = spec => {
    if (/^(https?|mailto):/i.test(spec)) run(["/usr/bin/xdg-open", spec]).catch(e => console.error(e));
  };

  // Discord's own app pages stay in the window. Everything else (other sites, Discord's web site, help pages) opens in
  // Internet Explorer. discord.com pages that belong to the app are the ones below; the rest is the marketing site.
  const APP_PATHS = /^\/(app|login|register|channels|invite|gifts?|verify|reset|handoff|authorize-ip|reject-ip|reject-mfa|disable-[a-z-]+|popout|template|activities|oauth2|connections|billing|store|shop|library|quests|discovery|guild-discovery|servers|settings|account-standing|family-center|message-requests|ra|promos|wasntme|report|report-second-look|restore|snowsgiving|select-username|domain-migration|application-directory|member-verification[a-z-]*|open|link|activate|age-verification[a-z-]*)(\/|$|\?)/;
  const APP_HOSTS = /^((ptb|canary)\.)?discord(app)?\.com$/;
  const inside = u => {
    if (!u) return true;
    if (["about", "blob", "data", "javascript"].includes(u.scheme)) return true;
    if (TEST && (u.scheme === "file" || u.host === "127.0.0.1")) return true;
    return u.scheme === "https" && APP_HOSTS.test(u.host) && APP_PATHS.test(u.pathQueryRef);
  };

  // ---------------------------------------------------------------- 4. the window
  const mainWindows = new Set();
  const XUL = (doc, tag, attrs = {}, ...kids) => {
    const e = doc.createXULElement(tag);
    for (const [k, v] of Object.entries(attrs)) if (typeof v === "function") e.addEventListener(k, v); else e.setAttribute(k, v);
    e.append(...kids);
    return e;
  };

  const HELP = { topics: "https://support.discord.com/hc/en-us", keys: "https://support.discord.com/hc/en-us/articles/225977308",
    status: "https://discordstatus.com/", terms: "https://discord.com/terms", site: "https://discord.com/" };

  function buildMenus(win) {
    const doc = win.document, bar = doc.getElementById("main-menubar");
    if (!bar || doc.getElementById("dc-file")) return;
    const item = (label, key, cmd, extra = {}) => XUL(doc, "menuitem", { label, accesskey: key, command: cmd, ...extra });
    const sep = () => XUL(doc, "menuseparator");
    const menu = (id, label, key, showing, ...items) => {
      const pop = XUL(doc, "menupopup", showing ? { popupshowing: e => e.target === pop && showing(pop) } : {}, ...items);
      return XUL(doc, "menu", { id, label, accesskey: key, class: "dc-menu" }, pop);
    };
    const edit = (label, key, cmd, accel) => item(label, key, () => win.goDoCommand(cmd), { acceltext: accel, "data-cmd": cmd });
    const canDo = cmd => {
      try { const c = doc.commandDispatcher.getControllerForCommand(cmd); return !!c && c.isCommandEnabled(cmd); } catch (e) { return false; }
    };
    const b = () => win.gBrowser.selectedBrowser;
    const web = (label, key, u) => item(label, key, () => openOutside(u));
    const setDis = (el, off) => off ? el.setAttribute("disabled", "true") : el.removeAttribute("disabled");
    const setChk = (el, on) => on ? el.setAttribute("checked", "true") : el.removeAttribute("checked");
    bar.append(
      menu("dc-file", "File", "F", pop => { pop.querySelector("[data-exit]").hidden = pop.querySelector("[data-exitsep]").hidden = !getBool("paneless.discord.tray", false); },
        item("Open Received Files", "F", () => openFolder()), sep(),
        item("Close", "C", () => win.close(), { acceltext: "Alt+F4" }),
        XUL(doc, "menuseparator", { "data-exitsep": "1" }),
        item("Exit", "x", () => quit(), { "data-exit": "1" })),
      menu("dc-edit", "Edit", "E", pop => { for (const m of pop.querySelectorAll("[data-cmd]")) setDis(m, !canDo(m.dataset.cmd)); },
        edit("Undo", "U", "cmd_undo", "Ctrl+Z"), sep(), edit("Cut", "t", "cmd_cut", "Ctrl+X"), edit("Copy", "C", "cmd_copy", "Ctrl+C"),
        edit("Paste", "P", "cmd_paste", "Ctrl+V"), sep(), edit("Select All", "A", "cmd_selectAll", "Ctrl+A")),
      menu("dc-view", "View", "V", pop => {
          setChk(pop.querySelector("[data-sb]"), getBool("paneless.discord.statusbar", true));
          setDis(pop.querySelector("[data-stop]"), !b().webProgress?.isLoadingDocument);
          setChk(pop.querySelector("[data-fs]"), win.fullScreen);
        },
        item("Status Bar", "B", () => Services.prefs.setBoolPref("paneless.discord.statusbar", !getBool("paneless.discord.statusbar", true)), { type: "checkbox", "data-sb": "1" }), sep(),
        menu("dc-goto", "Go To", "o", pop => {
            setDis(pop.querySelector("[data-back]"), !win.gBrowser.canGoBack); setDis(pop.querySelector("[data-fwd]"), !win.gBrowser.canGoForward);
          },
          item("Back", "B", () => win.gBrowser.goBack(), { acceltext: "Alt+Left Arrow", "data-back": "1" }),
          item("Forward", "F", () => win.gBrowser.goForward(), { acceltext: "Alt+Right Arrow", "data-fwd": "1" })),
        item("Stop", "p", () => b().stop(), { "data-stop": "1" }),
        item("Refresh", "R", () => refresh(win), { acceltext: "F5" }), sep(),
        item("Full Screen", "F", () => { win.fullScreen = !win.fullScreen; }, { type: "checkbox", acceltext: "F11", "data-fs": "1" })),
      menu("dc-tools", "Tools", "T", null,
        item("Volume Control", "V", () => run(["/usr/bin/env", "sh", "-c", "command -v paneless-tray >/dev/null && exec paneless-tray --mixer; exec pavucontrol"]).catch(e => console.error(e))), sep(),
        item("Options...", "O", () => options(win))),
      menu("dc-help", "Help", "H", null,
        web("Discord Help Topics", "H", HELP.topics), web("Keyboard Shortcuts", "K", HELP.keys), sep(),
        web("Discord Service Status", "S", HELP.status), web("Discord Terms of Service", "T", HELP.terms), web("Discord Home Page", "P", HELP.site), sep(),
        item("About Discord", "A", () => helper(win, ["about"]).catch(e => console.error(e)))));
    // "command" attributes above are functions: XUL() turns them into listeners
  }

  // Firefox's own shortcuts (new tab, bookmarks, developer tools ...) would do hidden things here: only ours are left.
  function buildKeys(win) {
    const doc = win.document, old = doc.getElementById("mainKeyset");
    const keep = new Set(["key_undo", "key_redo", "key_cut", "key_copy", "key_paste", "key_delete", "key_selectAll"]);
    for (const k of doc.querySelectorAll("keyset > key")) if (!keep.has(k.id)) k.setAttribute("disabled", "true");   // kept in place: Firefox looks some of them up
    const ks = XUL(doc, "keyset", { id: "dc-keys" });
    const key = (a, fn) => ks.append(XUL(doc, "key", { ...a, command: fn }));
    key({ keycode: "VK_F5" }, () => refresh(win));
    key({ key: "r", modifiers: "accel" }, () => refresh(win));
    key({ keycode: "VK_F11" }, () => { win.fullScreen = !win.fullScreen; });
    key({ keycode: "VK_LEFT", modifiers: "alt" }, () => win.gBrowser.canGoBack && win.gBrowser.goBack());
    key({ keycode: "VK_RIGHT", modifiers: "alt" }, () => win.gBrowser.canGoForward && win.gBrowser.goForward());
    old.parentNode.append(ks);
    // Windows 2000 shows the underlined letters only once Alt is pressed
    const root = doc.documentElement;
    win.addEventListener("keydown", e => { if (e.key === "Alt" || e.key === "F10") root.setAttribute("dc-alt", "true"); }, true);
    for (const ev of ["mousedown", "blur", "DOMMenuBarInactive"]) win.addEventListener(ev, e => { if (ev !== "blur" || e.target === win) root.removeAttribute("dc-alt"); }, true);
  }

  const setStatus = (win, text) => { const e = win.document.getElementById("dc-status-text"); if (e) e.textContent = text; };
  function buildStatusBar(win) {
    const doc = win.document;
    if (doc.getElementById("dc-status")) return;
    const H = (cls, id) => { const d = doc.createElementNS("http://www.w3.org/1999/xhtml", "div"); d.className = cls; if (id) d.id = id; return d; };
    const bar = H("dc-status", "dc-status");
    const text = H("dc-pane dc-main", "dc-status-text"), use = H("dc-pane dc-use", "dc-status-use"), site = H("dc-pane dc-site", "dc-status-site");
    bar.setAttribute("role", "status");
    const grip = H("dc-grip"); grip.addEventListener("mousedown", e => { if (e.button === 0) win.beginResizeDrag?.(e, 0, 0); });
    bar.append(text, use, site, grip);
    doc.body.append(bar);
    const vis = () => { bar.hidden = !getBool("paneless.discord.statusbar", true) && !signInPage(win) && !win.__dcUse; };
    win.__dcStatusVis = vis;
    Services.prefs.addObserver("paneless.discord.statusbar", vis);
    win.addEventListener("unload", () => Services.prefs.removeObserver("paneless.discord.statusbar", vis));
    vis();
  }
  // The address must always be visible where a password is typed, and "in use" while the microphone, camera or screen is on:
  // the status bar cannot be hidden then.
  const signInPage = win => { try { return /^\/(login|register|reset|verify|handoff|authorize-ip)/.test(win.gBrowser.currentURI.filePath); } catch (e) { return true; } };

  function showSite(win) {
    const e = win.document.getElementById("dc-status-site");
    if (!e) return;
    const u = win.gBrowser.currentURI, st = win.gBrowser.securityUI?.state ?? 0;
    const secure = !!(st & Ci.nsIWebProgressListener.STATE_IS_SECURE);
    let host = "";
    try { host = u.displayHost; } catch (x) { /* about: pages have none */ }
    e.textContent = host; e.toggleAttribute("secure", secure && !!host);
    e.title = !host ? "" : secure ? "The connection to " + host + " is secure (SSL)" : "The connection to " + host + " is not secure";
    win.__dcStatusVis?.();
  }

  function titleFor(browser) {
    // Discord names its pages "(2) Discord | #general | Server": the program name goes last, as in every Windows program
    if (/^about:/.test(browser.documentURI?.spec || "")) return "Discord";                    // "Problem loading page"
    let t = (browser.contentTitle || "").replace(/\s+/g, " ").trim(), n = "";
    const m = t.match(/^(\(\d+\)|•)\s*/); if (m) { n = m[1] === "•" ? "" : m[1] + " "; t = t.slice(m[0].length); }
    t = t.replace(/^Discord\s*[|\-–]\s*/, "").replace(/\s*[|\-–]\s*Discord$/, "").replace(/ \| /g, " - ");
    if (!t || t === "Discord" || /^(https?|file|about):/.test(t) || /^discord\.com/.test(t)) return n + "Discord";
    return n + t + " - Discord";
  }

  function refresh(win) {
    const br = win.gBrowser.selectedBrowser, u = win.gBrowser.currentURI;
    if (u.scheme === "about") loadStart(win); else br.reload();
  }
  function loadStart(win) {
    win.gBrowser.selectedBrowser.loadURI(uri(START), { triggeringPrincipal: Services.scriptSecurityManager.getSystemPrincipal() });
  }
  const openFolder = async () => {
    let dir = await lazy.Downloads.getPreferredDownloadsDirectory().catch(() => null);
    try { dir = Services.prefs.getComplexValue("browser.download.lastDir", Ci.nsIFile).path; } catch (e) { /* nothing saved yet */ }
    if (dir) run(["/usr/bin/xdg-open", dir]).catch(e => console.error(e));
  };

  // ---- permission boxes: Firefox's own request code, with a Windows 2000 dialog in place of its pop-up panel
  const pending = new Set();
  function permissionBoxes(win) {
    const doc = win.document, PN = win.PopupNotifications;
    if (!PN || PN.__dc) return;
    PN.__dc = true;
    const own = [], NOTICE = new Set(["web-notifications", "desktop-notification"]);
    const finish = (n, topic, noUser) => {
      const i = own.indexOf(n); if (i >= 0) own.splice(i, 1);
      n.box?.kill(0); n.box = null;                      // the page took its request back: the box goes too
      try { n.options.eventCallback?.call(n, topic, null, noUser); } catch (e) { console.error(e); }
    };
    const menuList = id => {
      const l = doc.getElementById(id);
      return l ? [...l.querySelectorAll("menuitem")].filter(m => m.value !== "-1").map(m => [m.value, m.label]) : [];
    };
    async function ask(n) {
      const id = n.id, args = ["ask"], opt = n.options;
      const q = { id, host: opt.name || "discord.com", remember: opt.checkbox && !opt.checkbox.checkedState?.disableMainAction ? 1 : 0 };
      const lists = {};
      if (id === "webRTC-shareDevices") {
        const shown = x => { const e = doc.getElementById(x); return e && !e.hidden; };
        if (shown("webRTC-selectMicrophone")) lists.mic = menuList("webRTC-selectMicrophone-menulist");
        if (shown("webRTC-selectCamera")) lists.cam = menuList("webRTC-selectCamera-menulist");
        if (shown("webRTC-selectWindowOrScreen")) lists.screen = menuList("webRTC-selectWindow-menulist");
        if (shown("webRTC-selectSpeaker")) lists.speaker = [...doc.getElementById("webRTC-selectSpeaker-richlistbox").children].map(m => [m.value, m.label || m.querySelector("label")?.value || ""]);
      } else q.text = String(n.message || "").replace("<>", q.host).replace("{}", opt.secondName || "");
      if (NOTICE.has(id)) q.remember = 1;
      if (lists.screen) q.remember = 0;                  // the screen is asked for every time
      args.push("--query", JSON.stringify({ ...q, lists }));
      let r = null;
      try { r = JSON.parse((await helper(win, args, p => { n.box = p; })).out || "null"); } catch (e) { console.error(e); }
      n.box = null;
      // Firefox would refuse without asking for a while after one "No", and keep an answer about notices for ever. Here an
      // answer counts once, or for notices until Discord is closed, unless "Do not ask me again" was marked.
      const settle = () => {
        try {
          lazy.SitePermissions.clearTemporaryBlockPermissions(n.browser);
          if (NOTICE.has(id) && !r?.remember) {
            const pr = n.browser.contentPrincipal;
            Services.perms.removeFromPrincipal(pr, "desktop-notification");
            if (r?.allow) Services.perms.addFromPrincipal(pr, "desktop-notification", Services.perms.ALLOW_ACTION, Services.perms.EXPIRE_SESSION);
          }
        } catch (e) { console.error(e); }
      };
      if (!own.includes(n)) return;                      // the page took its request back in the meantime
      const state = { checkboxChecked: !!r?.remember, source: "button" };
      const no = n.secondaryActions?.[0];
      if (r?.allow) {
        const pick = (list, v) => { const l = doc.getElementById(list); if (l && v != null) { l.value = v; if (l.selectedItem?.value !== v) l.selectedItem = [...l.querySelectorAll("menuitem,richlistitem")].find(m => m.value === v); } };
        pick("webRTC-selectMicrophone-menulist", r.mic); pick("webRTC-selectCamera-menulist", r.cam);
        pick("webRTC-selectWindow-menulist", r.screen); pick("webRTC-selectSpeaker-richlistbox", r.speaker);
        try { await n.mainAction?.callback(state); } catch (e) { console.error(e); }
      } else if (no) { try { await no.callback(state); } catch (e) { console.error(e); } }
      settle();
      finish(n, "removed", !r?.allow && !no);
    }
    PN.show = function (browser, id, message, anchorID, mainAction, secondaryActions, options = {}) {
      const n = { browser, id, message, anchorID, mainAction, secondaryActions, options, wasDismissed: false, owner: PN,
        remove() { PN.remove(n); }, reshow() {} };
      own.filter(o => o.id === id && o.browser === browser).forEach(o => finish(o, "removed", true));
      own.push(n);
      const p = (async () => {
        await Promise.resolve();                         // callers use the returned object in their callbacks
        if (options.eventCallback?.call(n, "showing") === true) { finish(n, "removed"); return; }   // already allowed by the user
        if (!own.includes(n)) return;
        await ask(n);
      })().catch(e => { console.error(e); finish(n, "removed", true); });
      pending.add(p); p.finally(() => pending.delete(p));
      return n;
    };
    const remove0 = PN.remove.bind(PN), get0 = PN.getNotification.bind(PN);
    PN.remove = n => { for (const x of [].concat(n)) if (own.includes(x)) finish(x, "removed", true); else if (x) remove0(x); };
    PN.getNotification = (id, browser) => {
      const want = [].concat(id), l = own.filter(o => want.includes(o.id) && (!browser || o.browser === browser));
      return Array.isArray(id) ? (l.length ? l : get0(id, browser)) : l[0] || get0(id, browser);
    };
  }

  async function options(win) {
    const cur = { tray: getBool("paneless.discord.tray", false), statusbar: getBool("paneless.discord.statusbar", true), perms: {} };
    const pr = Services.scriptSecurityManager.createContentPrincipalFromOrigin("https://discord.com");
    const PM = { microphone: "microphone", camera: "camera", notifications: "desktop-notification" };
    for (const [k, v] of Object.entries(PM)) cur.perms[k] = Services.perms.testExactPermissionFromPrincipal(pr, v);
    let r = null;
    try { r = JSON.parse((await helper(win, ["options", "--query", JSON.stringify(cur)])).out || "null"); } catch (e) { console.error(e); }
    if (!r) return;
    Services.prefs.setBoolPref("paneless.discord.tray", !!r.tray);
    Services.prefs.setBoolPref("paneless.discord.statusbar", !!r.statusbar);
    for (const [k, v] of Object.entries(PM)) if (r.perms && r.perms[k] !== cur.perms[k]) {
      if (r.perms[k]) Services.perms.addFromPrincipal(pr, v, r.perms[k]); else Services.perms.removeFromPrincipal(pr, v);
    }
    if (r.forget) {                                      // the owner asked to remove the saved sign-in from this computer
      await new Promise(res => Services.clearData.deleteData(Ci.nsIClearDataService.CLEAR_ALL, res));
      loadStart(win);
    }
  }

  // ---- closing, the icon by the clock
  let trayOn = false, trayProc = null, quitting = false;
  const quit = () => { quitting = true; Services.startup.quit(Ci.nsIAppStartup.eForceQuit); };
  const base = win => win.docShell.treeOwner.QueryInterface(Ci.nsIInterfaceRequestor).getInterface(Ci.nsIBaseWindow);
  function show(win) {
    const hidden = win.__dcHidden, back = hidden && win.__dcAt;    // nsIBaseWindow.visibility always says true
    win.__dcHidden = false; base(win).visibility = true;
    // marco would place it anew, some time after it appears
    if (back) for (const t of [60, 250, 600]) win.setTimeout(() => { if (!win.closed && (win.screenX !== back[0] || win.screenY !== back[1])) win.moveTo(...back); }, t);
    if (win.windowState === win.STATE_MINIMIZED) win.restore();
    win.focus();
    // the click was on another program's icon: marco then leaves the window inactive
    if (hidden) helper(win, ["front"]).catch(() => {});
  }
  function hideToTray(win) {
    win.__dcAt = win.windowState === win.STATE_NORMAL ? [win.screenX, win.screenY] : null;
    base(win).visibility = false; win.__dcHidden = true;
    if (trayOn) return;
    trayOn = true;
    helper(win, ["tray"], p => { trayProc = p; }).then(r => {   // ends when its icon is used ("open" or "exit") or by unhide()
      trayOn = false; trayProc = null;
      if (win.__dcShown) { win.__dcShown = false; return; }
      if (/exit/.test(r?.out || "exit")) quit(); else show(win);
    }).catch(() => { trayOn = false; show(win); });
  }

  function linkPolicy(win) {
    const real = win.browserDOMWindow;                   // Firefox makes it a moment after the window: setup() calls this twice
    if (!real || win.__dcLinks) return;
    win.__dcLinks = true;
    const NEWWIN = Ci.nsIBrowserDOMWindow.OPEN_NEWWINDOW;
    const wrap = (name, i) => function (u, ...a) {
      if (u && !inside(u)) { openOutside(u.spec); return null; }
      if (a[1] !== Ci.nsIBrowserDOMWindow.OPEN_PRINT_BROWSER && a[1] !== Ci.nsIBrowserDOMWindow.OPEN_CURRENTWINDOW) a[1] = NEWWIN;
      return real[name](u, ...a);
    };
    const o = { QueryInterface: ChromeUtils.generateQI(["nsIBrowserDOMWindow"]), canClose: () => real.canClose(), get tabCount() { return real.tabCount; } };
    for (const n of ["createContentWindow", "openURI", "createContentWindowInFrame", "openURIInFrame"]) o[n] = wrap(n);
    win.browserDOMWindow = o;
  }
  // the same rule for a link that would replace the page in our window
  Services.obs.addObserver({ observe(ch) {
    try {
      const h = ch.QueryInterface(Ci.nsIHttpChannel), li = h.loadInfo;
      if (li.externalContentPolicyType !== Ci.nsIContentPolicy.TYPE_DOCUMENT || inside(h.URI)) return;
      h.cancel(Components.results.NS_BINDING_ABORTED);
      openOutside(h.URI.spec);
      // a window that was opened for this link only has nothing to show
      const w = li.browsingContext?.topChromeWindow;
      if (w && w.__dcDone && !mainWindows.has(w) && w.gBrowser.currentURI.spec === "about:blank") w.setTimeout(() => w.close(), 0);
    } catch (e) { console.error(e); }
  } }, "http-on-modify-request");

  // ---- no network: a Windows 2000 error box with Retry, and the page comes back by itself when the network does
  let errorBox = false;
  const isErrorPage = win => /^about:(neterror|certerror)/.test(win.gBrowser.selectedBrowser.documentURI?.spec || "");
  async function netError(win) {
    if (errorBox || trayOn) return;
    errorBox = true;
    let r = null;
    try { r = await helper(win, ["neterror", "--query", JSON.stringify({ offline: Services.io.offline || !Services.io.connectivity })]); } catch (e) { console.error(e); }
    errorBox = false;
    if (/retry/.test(r?.out || "") && isErrorPage(win)) loadStart(win);
  }
  Services.obs.addObserver({ observe(_s, _t, data) {
    if (data !== "up") return;
    for (const w of mainWindows) if (isErrorPage(w)) loadStart(w);
  } }, "network:link-status-changed");

  // ---- "microphone in use" in the status bar (Firefox's own window for this is off)
  let webrtc = null;
  function updateUse() {
    const t = [webrtc?.showMicrophoneIndicator && "Microphone", webrtc?.showCameraIndicator && "Camera", webrtc?.showScreenSharingIndicator && "Screen"].filter(Boolean);
    for (const w of mainWindows) { const e = w.document.getElementById("dc-status-use"); if (e) { e.textContent = t.length ? t.join(", ") + " in use" : ""; e.toggleAttribute("on", !!t.length); w.__dcUse = !!t.length; w.__dcStatusVis?.(); } }
  }
  function watchUse() {
    if (webrtc) return;
    try {
      const ui = ChromeUtils.importESModule("resource:///modules/webrtcUI.sys.mjs").webrtcUI, real = ui.updateGlobalIndicator;
      if (typeof real !== "function") throw new Error("webrtcUI changed");
      ui.updateGlobalIndicator = function (...a) { const r = real.apply(this, a); updateUse(); return r; };
      webrtc = ui;
    } catch (e) { console.error(e); Services.prefs.setBoolPref("privacy.webrtc.hideGlobalIndicator", false); }   // then Firefox shows its own
  }

  // The window opens where it was closed. marco places every new window itself, so it is moved back once it is on the screen.
  const saved = k => { const v = parseInt(Services.xulStore.getValue("chrome://browser/content/browser.xhtml", "main-window", k), 10); return isNaN(v) ? null : v; };
  function putBack(win) {
    const x = saved("screenX"), y = saved("screenY");
    if (x === null || y === null || saved("sizemode") === "maximized") return;
    let n = 0;
    const go = () => {
      if (win.closed || ++n > 60) return;
      if (win.windowState !== win.STATE_NORMAL || win.__dcHidden || win.__dcSeen !== true) { win.setTimeout(go, 50); return; }
      const s = win.screen, w = win.outerWidth, h = win.outerHeight;
      win.moveTo(Math.max(s.availLeft, Math.min(x, s.availLeft + s.availWidth - Math.min(w, 200))), Math.max(s.availTop, Math.min(y, s.availTop + s.availHeight - Math.min(h, 60))));
    };
    win.addEventListener("MozAfterPaint", () => { win.__dcSeen = true; go(); }, { once: true });
  }

  function setup(win) {
    const doc = win.document, root = doc.documentElement;
    if (root.getAttribute("windowtype") !== "navigator:browser" || !win.gBrowser) return;
    linkPolicy(win);
    if (win.__dcDone) return;
    win.__dcDone = true;
    dressFrame(win);
    const main = mainWindows.size === 0;
    root.setAttribute("icon", "paneless-discord");
    root.setAttribute("dc-window", main ? "main" : "popup");
    const br = win.gBrowser;
    br.getWindowTitleForBrowser = titleFor;
    if (win.setToolbarVisibility) win.setToolbarVisibility(doc.getElementById("toolbar-menubar"), true, false);
    buildMenus(win); buildKeys(win); buildStatusBar(win); permissionBoxes(win); watchUse();
    // link addresses go to our status bar
    const X = win.XULBrowserWindow;
    if (X) {
      const over = X.setOverLink.bind(X);
      X.setOverLink = (url, ...a) => { setStatus(win, url || win.__dcState || ""); try { over(url, ...a); } catch (e) { /* no address bar */ } };
    }
    const L = Ci.nsIWebProgressListener;
    const say = t => { win.__dcState = t; setStatus(win, t); };
    const cover = on => root.toggleAttribute("dc-error", !!on || isErrorPage(win));   // Firefox's own error page stays covered: our box says it
    const listener = {
      QueryInterface: ChromeUtils.generateQI(["nsIWebProgressListener", "nsISupportsWeakReference"]),
      onStateChange(wp, _r, f, status) {
        if (!wp.isTopLevel || !(f & L.STATE_IS_NETWORK)) return;
        if (f & L.STATE_START) say("Connecting to Discord...");
        else if (f & L.STATE_STOP) {
          say("Done"); cover(false);
          if (main) win.setTimeout(() => { if (isErrorPage(win)) { say("Cannot connect to Discord"); netError(win); } }, 50);
        }
      },
      onLocationChange(wp, _r, _u, flags) {
        if (!wp.isTopLevel) return;
        cover(flags & L.LOCATION_CHANGE_ERROR_PAGE);
        showSite(win);
      },
      onSecurityChange() { showSite(win); },
      onStatusChange() {}, onProgressChange() {}, onContentBlockingEvent() {},
    };
    win.__dcListener = listener;                         // keeps it alive
    br.addProgressListener(listener);
    br.updateTitlebar(); showSite(win); say(""); cover(false);
    if (main) {
      mainWindows.add(win);
      putBack(win);
      win.setTimeout(() => { if (!inside(br.currentURI) || br.currentURI.spec === "about:blank" && !br.selectedBrowser.webProgress?.isLoadingDocument) loadStart(win); }, 3000);
      win.addEventListener("close", e => {
        if (!quitting && getBool("paneless.discord.tray", false)) { e.preventDefault(); e.stopImmediatePropagation(); hideToTray(win); }
      }, true);
      win.addEventListener("unload", () => { mainWindows.delete(win); if (!mainWindows.size && !quitting) quit(); }, { once: true });
    }
  }
  for (const t of ["browser-window-before-show", "browser-delayed-startup-finished"])
    Services.obs.addObserver({ observe(w) { try { setup(w); } catch (e) { console.error("Discord window: " + e + "\n" + e.stack); } } }, t);

  // ---- downloads: progress in the status bar (Save As asks first, always)
  Services.obs.addObserver({ observe() {
    lazy.Downloads.getList(lazy.Downloads.ALL).then(l => l.addView({
      onDownloadChanged(d) {
        const name = d.target.path.split("/").pop();
        const t = d.succeeded ? "Download complete: " + name : d.error ? "Cannot save " + name : d.canceled ? "" :
          d.hasProgress ? `Saving ${name} (${d.progress}% completed)` : "Saving " + name;
        for (const w of mainWindows) setStatus(w, t);
      },
    })).catch(e => console.error(e));
  } }, "browser-delayed-startup-finished");

  // ---- single instance: a second start only brings the window to the front
  const CID = Components.ID("{5f0f6c1e-2b0c-4f0e-9d3a-6c2f6d1c2b77}"), CONTRACT = "@paneless/discord-single;1";
  const handler = { QueryInterface: ChromeUtils.generateQI(["nsICommandLineHandler", "nsIFactory"]), helpInfo: "",
    createInstance(iid) { return handler.QueryInterface(iid); },
    handle(cl) {
      if (cl.state === Ci.nsICommandLine.STATE_INITIAL_LAUNCH) return;
      cl.preventDefault = true;
      while (cl.length) cl.removeArguments(0, 0);
      for (const w of mainWindows) { if (trayProc) { w.__dcShown = true; trayProc.kill(0); } show(w); }
    } };
  try {
    Components.manager.QueryInterface(Ci.nsIComponentRegistrar).registerFactory(CID, "PANELESS Discord single instance", CONTRACT, handler);
    Services.catMan.addCategoryEntry("command-line-handler", "a-paneless-discord", CONTRACT, false, true);
  } catch (e) { console.error(e); }
}
