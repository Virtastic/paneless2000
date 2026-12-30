/* PANELESS Outlook Express: the main window's frame: bands, folder bar, status bar, title, start page, profile defaults, self-check. */
import { ctx, folder, isMail, hdrs } from "chrome://paneless-oe/content/oe-ctx.sys.mjs";
import { UI } from "chrome://paneless-oe/content/oe-ui.sys.mjs";

const MAIN = "chrome://messenger/content/messenger.xhtml", NAME = "Outlook Express";

export function init(OE) {
  const { S } = OE, F = Ci.nsMsgFolderFlags;
  OE.sheet(MAIN, "frame.css"); OE.sheet(MAIN, "main.css");

  // ---- profile: Local Folders with Outlook Express's five folders in its order (once per start; creates only what is missing)
  let profileDone = false;
  const profile = () => {
    if (profileDone) return;
    profileDone = true;
    const am = S.MailServices.accounts;
    let local = null;
    try { local = am.localFoldersServer; } catch (e) {}
    if (!local) { am.createLocalMailAccount(); local = am.localFoldersServer; }
    const root = local.rootFolder;
    for (const [name, flag] of [["Inbox", F.Inbox], ["Sent", F.SentMail], ["Drafts", F.Drafts]]) {
      try {
        let f = root.getChildNamed(name);
        if (!f) { root.createSubfolder(name, null); f = root.getChildNamed(name); }
        if (f && !f.getFlag(flag)) f.setFlag(flag);
      } catch (e) { try { root.createSubfolder(name, null); root.getChildNamed(name)?.setFlag(flag); } catch (e2) { OE.err("profile " + name, e2); } }
    }
    [F.Inbox, F.Queue, F.SentMail, F.Trash, F.Drafts].forEach((flag, n) => {
      try {
        const f = [...root.subFolders].find(x => x.getFlag(flag));
        if (f && f.userSortOrder == Ci.nsIMsgFolder.NO_SORT_VALUE) f.userSortOrder = n + 1;
      } catch (e) {}
    });
    Services.xulStore.setValue(MAIN, "spacesToolbar", "hidden", "true");
    Services.xulStore.setValue(MAIN, "toolbar-menubar", "autohide", "false");
  };

  // ---- the start page takes the place of Thunderbird's Account Central
  const E10S = S.MailE10SUtils, orig = E10S.loadURI;
  E10S.loadURI = function (browser, uri, ...rest) {
    if (!OE.plain && browser?.id == "accountCentralBrowser" && String(uri).startsWith("chrome://messenger/content/msgAccountCentral.xhtml"))
      uri = OE.BASE + "win/start.xhtml";
    return orig.call(this, browser, uri, ...rest);
  };
  OE.onPlain(() => { E10S.loadURI = orig; });

  OE.sheet(/^(chrome:\/\/(messenger|global|calendar)\/content\/|about:(3pane|message|addressbook|preferences|accountsettings))/, "menus.css");

  // ---- scroll bars: one agent sheet for all documents, taken away again when the skin is switched off
  const sss = Cc["@mozilla.org/content/style-sheet-service;1"].getService(Ci.nsIStyleSheetService), bars = Services.io.newURI(OE.BASE + "skin/scrollbars.css");
  try { sss.loadAndRegisterSheet(bars, sss.AGENT_SHEET); } catch (e) { OE.err("scroll bars", e); }
  OE.onPlain(() => { if (sss.sheetRegistered(bars, sss.AGENT_SHEET)) sss.unregisterSheet(bars, sss.AGENT_SHEET); });

  // ---- window
  const place = (win, root, w, h) => {                            // first start: a normal window, as Windows would place it
    const W = win.screen.availWidth, H = win.screen.availHeight;
    root.setAttribute("width", Math.min(W - 20, Math.max(w, Math.round(W * 0.8)))); root.setAttribute("height", Math.min(H - 20, Math.max(h, Math.round(H * 0.85))));
    root.setAttribute("screenX", win.screen.availLeft + 22); root.setAttribute("screenY", win.screen.availTop + 22);
  };
  OE.onEarly(MAIN, (win, doc) => {
    doc.documentElement.setAttribute("icon", "oemain");           // chrome/icons/default/oemain*.png
    if (!Services.xulStore.hasValue(MAIN, doc.documentElement.id, "width")) place(win, doc.documentElement, 780, 540);
  });
  OE.onDocument(MAIN, (win, doc) => {
    try { profile(); } catch (e) { OE.err("profile", e); }
    const root = doc.documentElement;
    root.setAttribute("paneless-oe", "main");
    const mb = doc.getElementById("toolbar-menubar"), menubar = doc.getElementById("mail-menubar"), toolbox = doc.getElementById("navigation-toolbox");
    mb.setAttribute("autohide", "false"); mb.removeAttribute("inactive");
    // bands: menu bar, toolbar, folder bar
    const el = (t, a, ...k) => OE.el(doc, t, a, ...k);
    mb.classList.add("oe-band");
    mb.prepend(el("div", { class: "oe-grip" }));
    const flag = el("div", { class: "oe-flag", id: "oe-flag" });
    mb.append(flag);
    UI.menubar(OE, win, menubar, UI.MENUS.main);
    const tb = el("div", { id: "oe-toolbar", class: "oe-band" }), bar = el("div", { id: "oe-folderbar" }, el("i", {}), el("span", {}, NAME));
    toolbox.after(tb, el("div", { class: "oe-band-end", id: "oe-toolbar-end" }), bar);
    const mail = w => isMail(w);
    UI.toolbar(OE, win, tb, [
      { c: "message.new", n: 22, l: "New Mail", tip: "New Message", drop: "newDrop" }, 0,
      { c: "message.reply", n: 32, l: "Reply", tip: "Reply to Sender", when: mail }, { c: "message.replyall", n: 33, l: "Reply All", tip: "Reply All", when: mail },
      { c: "message.forward", n: 9, l: "Forward", tip: "Forward", when: mail }, 0,
      { c: "message.print", n: 29, l: "Print", tip: "Print", when: mail }, { c: "message.delete", n: 5, l: "Delete", tip: "Delete", when: mail }, 0,
      { c: "sendrecv.all", n: 36, l: "Send/Recv", tip: "Send and Receive All", drop: () => [...UI.MENUS.sendrecvDrop, ...(OE.accountItems?.(win) || [])] }, 0,
      { c: "tools.addressbook", n: 0, l: "Addresses", tip: "Address Book" }, { c: "find.message", n: 7, l: "Find", tip: "Find", drop: "findDrop", dropAlways: true },
    ]);
    const status = el("div", { id: "oe-status" });
    doc.getElementById("status-bar").after(status);
    UI.statusbar(OE, win, status, [
      { id: "oe-count", flex: "1 1 0" }, { id: "oe-online", icon: "online", text: "Working Online", flex: "0 0 126px", dbl: "app.offline" },
      { id: "oe-newmail", icon: "mail", text: "", flex: "0 0 171px" }]);
    UI.cues(OE, win);
    UI.keys(OE, win, UI.KEYS.main, ["mailKeys", "browserKeys", "calendar-keys"]);

    // ---- what the frame shows
    const count = doc.getElementById("oe-count").firstChild, online = doc.getElementById("oe-online"), title = doc.querySelector("title");
    let busy = false;
    const update = () => {
      if (OE.plain || win.closed) return;
      const f = folder(win), a3 = ctx(win).a3, real = f && !f.isServer, name = f ? (f.isServer ? f.server.prettyName : f.localizedName) : NAME;
      const want = f ? name + " - " + NAME : NAME;
      if (a3 && doc.title != want && !busy) { busy = true; doc.title = want; busy = false; }
      bar.lastChild.textContent = a3 ? name : doc.title;
      bar.setAttribute("icon", !f ? "root" : f.isServer ? (f.server.type == "none" ? "local" : f.server.type == "nntp" ? "news" : "server") : OE.folderIcon?.(f) || "folder");
      count.textContent = real ? `${f.getTotalMessages(false)} message(s), ${f.getNumUnread(false)} unread` : "";
      online.toggleAttribute("offline", Services.io.offline);
      online.firstChild.textContent = Services.io.offline ? "Working Offline" : "Working Online";
    };
    OE.updateFrame = w => w == win && update();
    OE.prompt = (w, text) => UI.prompt(w, text);
    let t = 0;
    const soon = () => { if (!t) t = win.setTimeout(() => { t = 0; update(); UI.refresh(win); }, 50); };
    win.OEupdate = soon;
    new win.MutationObserver(() => { if (!busy) update(); }).observe(title || root, { childList: true, characterData: true, subtree: true });
    for (const ev of ["folderURIChanged", "MsgLoaded", "TabSelect", "select"]) win.addEventListener(ev, soon, true);
    for (const topic of ["mail:updateToolbarItems", "network:offline-status-changed"]) {
      Services.obs.addObserver(soon, topic);
      win.addEventListener("unload", () => Services.obs.removeObserver(soon, topic), { once: true });
    }
    const fl = { QueryInterface: ChromeUtils.generateQI(["nsIFolderListener"]), onFolderIntPropertyChanged: soon, onFolderAdded() {}, onMessageAdded() {}, onFolderRemoved: soon, onMessageRemoved() {},
      onFolderPropertyChanged() {}, onFolderBoolPropertyChanged() {}, onFolderPropertyFlagChanged: soon, onFolderEvent() {} };
    S.MailServices.mailSession.AddFolderListener(fl, Ci.nsIFolderListener.intPropertyChanged | Ci.nsIFolderListener.removed | Ci.nsIFolderListener.propertyFlagChanged);
    win.addEventListener("unload", () => S.MailServices.mailSession.RemoveFolderListener(fl), { once: true });
    update();
    OE.onPlain(() => {
      for (const e of [tb, doc.getElementById("oe-toolbar-end"), bar, status, flag, mb.querySelector(".oe-grip")]) e?.remove();
      mb.classList.remove("oe-band");
    });
  });

  // link addresses in the status bar; the Windows flag moves while Thunderbird is busy
  OE.onLoad(MAIN, (win, doc) => {
    const fb = win.MsgStatusFeedback;
    if (fb) {
      const over = fb.setOverLink;
      fb.setOverLink = function (url, ...r) { if (OE.plain) return over?.call(this, url, ...r); let u = url; try { u = Services.textToSubURI.unEscapeURIForUI(url); } catch (e) {} UI.prompt(win, u || null); return undefined; };
    }
    const bar = doc.getElementById("statusbar-progresspanel"), flag = doc.getElementById("oe-flag");
    UI.busy = w => w == win ? bar && !bar.hidden : false;
    if (bar && flag) new win.MutationObserver(() => flag.toggleAttribute("busy", !bar.hidden)).observe(bar, { attributes: true, attributeFilter: ["hidden"] });
  });

  // ---- self-check: everything the skin leans on in this window. A reason sends every window back to Thunderbird's plain look.
  OE.check(MAIN, (win, doc) => {
    const vis = id => { const e = doc.getElementById(id), r = e?.getBoundingClientRect(); return !!r && r.width > 20 && r.height > 8; };
    if (!vis("mail-menubar")) return "menu bar missing";
    if (!vis("oe-toolbar")) return "toolbar missing";
    if (doc.querySelectorAll("#mail-menubar > menu.oe-menu").length != 6) return "menus missing";
    const a3 = win.gTabmail?.currentAbout3Pane;
    if (win.gTabmail && win.gTabmail.selectedTab?.mode?.name == "mail3PaneTab" && !a3) return "three-pane page missing";
    if (a3) {
      if (!a3.commandController?.supportsCommand("cmd_deleteMessage")) return "message commands missing";
      const bad = OE.check3Pane?.(a3);
      if (bad) return bad;
    }
    OE.markHealthy();
    OE.log("self-check passed: main window");
    return "";
  }, 4000);
}
