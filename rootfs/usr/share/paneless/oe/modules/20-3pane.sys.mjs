/* PANELESS Outlook Express: folder list, contacts pane and message list (about:3pane). */
import { ctx, folder, hdrs, flag } from "chrome://paneless-oe/content/oe-ctx.sys.mjs";
import { UI } from "chrome://paneless-oe/content/oe-ui.sys.mjs";

const PANE = "about:3pane", ROW = 17;

export function init(OE) {
  const { S } = OE, F = Ci.nsMsgFolderFlags, M = Ci.nsMsgMessageFlags;
  OE.sheet(PANE, "pane.css");

  OE.folderIcon = f => (flag(f, "Inbox") ? "inbox" : flag(f, "Queue") ? "outbox" : flag(f, "SentMail") ? "sent" : flag(f, "Trash") ? "trash" : flag(f, "Drafts") ? "drafts" : f.getFlag(F.Junk) ? "junk" : "folder");

  // ---- the "Outlook Express" root and the start page
  const loadCentral = a3 => S.MailE10SUtils.loadURI(a3.document.getElementById("accountCentralBrowser"), "chrome://messenger/content/msgAccountCentral.xhtml");
  const setRoot = (a3, on) => { a3.oeRoot = on; a3.document.documentElement.toggleAttribute("oe-root", on); a3.browsingContext.topChromeWindow.OEupdate?.(); };
  OE.showRoot = a3 => {
    const local = S.MailServices.accounts.localFoldersServer.rootFolder;
    setRoot(a3, true);
    if (a3.gFolder == local) loadCentral(a3); else { a3.oeKeep = true; a3.displayFolder(local.URI); a3.oeKeep = false; }
    setRoot(a3, true);
    // the list has moved to the folder that stands in for the root: bring the root item itself into view
    const top = () => { if (a3.oeRoot) for (let n = a3.document.querySelector(".oe-root"); n; n = n.parentElement) if (n.scrollTop) n.scrollTop = 0; };
    top(); for (const ms of [0, 150]) a3.setTimeout(top, ms);
  };
  OE.leaveRoot = a3 => { if (a3.oeRoot) setRoot(a3, false); };
  OE.registerCommand("root.show", win => OE.showRoot(ctx(win).a3), win => !!ctx(win).a3);
  OE.refreshStart = win => { const a = ctx(win).a3; if (a?.oeRoot) loadCentral(a); };

  // ---- message list columns: ! clip flag From Subject Received (To and Sent for outgoing folders)
  const { ThreadPaneColumns: C } = ChromeUtils.importESModule("chrome://messenger/content/ThreadPaneColumns.mjs");
  const getDefault = C.getDefaultColumns;
  C.getDefaultColumns = function (f, synthetic) {
    const cols = getDefault.call(this, f, synthetic);
    if (OE.plain) return cols;
    try {
      const out = f && ["SentMail", "Queue", "Drafts"].some(n => flag(f, n));
      const order = ["priorityCol", "attachmentCol", "flaggedCol", out ? "recipientCol" : "senderCol", "subjectCol", "dateCol"];
      const first = order.map(id => cols.find(c => c.id == id)).filter(Boolean);
      for (const c of cols) c.hidden = !first.includes(c) && !(synthetic && c.id == "locationCol");
      const p = cols.find(c => c.id == "priorityCol");
      if (p) { p.icon = true; p.resizable = false; }
      const all = [...first, ...cols.filter(c => !first.includes(c))];
      all.forEach((c, i) => { c.ordinal = i; });
      return all;
    } catch (e) { OE.err("columns", e); return cols; }
  };
  OE.onPlain(() => { C.getDefaultColumns = getDefault; });
  try {
    if (!Services.xulStore.hasValue("chrome://messenger/content/messenger.xhtml", "columns", "widths"))
      ChromeUtils.importESModule("resource:///modules/XULStoreUtils.sys.mjs").XULStoreUtils.setValue("messenger", "columns", "widths", "senderCol:156,recipientCol:156,subjectCol:214,dateCol:130,receivedCol:130");
  } catch (e) { OE.err("column widths", e); }

  /** The envelope of a message, a cell of art/list.png. */
  OE.envelope = (h, props) => {
    const fl = h?.flags || 0, f = h?.folder;
    if (f?.server?.type == "nntp") return h.flags & M.Offline ? (fl & M.Read ? 25 : 24) : 26;
    if (fl & M.IMAPDeleted) return 31;
    if (f && (f.isSpecialFolder(F.Drafts, true) || f.isSpecialFolder(F.Queue, true))) return 11;
    if (f?.server?.type == "imap" && !(fl & M.Offline) && !(fl & M.Read) && f.getFlag(F.Offline) === false) return 30;
    return fl & M.Read ? 10 : 9;
  };
  const decorate = (a3, row) => {
    const doc = a3.document, i = row.index, view = a3.gDBView;
    const cell = [...row.children].find(c => !c.hidden && /^(sender|recipient|correspondent)col-column$/.test(c.classList[0])) ;
    if (!view || i < 0 || i >= view.rowCount) return;
    let h = null; try { h = view.getMsgHdrAt(i); } catch (e) {}
    const pr = h?.priority || 0, pcell = row.querySelector(".prioritycol-column");
    if (pcell) { pcell.textContent = ""; pcell.className = "prioritycol-column" + (pr >= Ci.nsMsgPriority.high ? " oe-high" : pr >= Ci.nsMsgPriority.lowest && pr <= Ci.nsMsgPriority.low ? " oe-low" : ""); }
    row.classList.toggle("oe-deleted", !!h && !!(h.flags & M.IMAPDeleted));
    if (!cell || !h) return;
    const text = cell.textContent, threaded = a3.gViewWrapper?.showThreaded;
    const box = OE.el(doc, "span", { class: "oe-from" });
    if (threaded) {
      const lvl = view.getLevel(i), kids = view.isContainer(i) && !view.isContainerEmpty(i);
      box.append(OE.el(doc, "span", { class: "oe-tw" + (kids ? " twisty " + (view.isContainerOpen(i) ? "open" : "closed") : ""), style: lvl ? `margin-left:${Math.min(lvl, 12) * 17}px` : null }));
    }
    const e = OE.el(doc, "i", { class: "oe-env", style: "--n:" + OE.envelope(h) });
    if (h.flags & (M.Replied | M.Forwarded)) e.append(OE.el(doc, "i", { style: "--n:" + (h.flags & M.Replied ? 0 : 1) }));
    box.append(e, OE.el(doc, "span", { class: "oe-text" }, text));
    cell.replaceChildren(box);
  };

  OE.onDocument(PANE, (win, doc) => {
    // run before the page's own load handlers create the first rows
    const patch = () => {
      const TR = win.customElements.get("thread-row");
      if (!TR || TR.prototype.oeFill) return !!TR;
      const fill = TR.prototype.fillRow;
      TR.prototype.oeFill = fill;
      TR.prototype.fillRow = function () { fill.call(this); if (!OE.plain) { try { decorate(win, this); } catch (e) { if (!win.oeRowErr) { win.oeRowErr = String(e); OE.err("row", e); } } } };
      TR.ROW_HEIGHT = ROW;
      return true;
    };
    if (!patch()) win.customElements.whenDefined("thread-row").then(patch);
    win.addEventListener("load", () => {
      patch();
      const tp = win.threadPane, density = tp?.densityChange;
      if (density) tp.densityChange = async function (...a) { await density.apply(this, a); if (!OE.plain) win.customElements.get("thread-row").ROW_HEIGHT = ROW; };
    }, { capture: true, once: true });
  });

  OE.onLoad(PANE, (win, doc) => {
    // nothing, or more than one message, selected: Outlook Express's own page (msoeres string 6156) instead of Thunderbird's
    const empty = doc.createElement("div"), said = doc.createElement("p");
    empty.id = "oe-empty"; said.textContent = "There is no message selected."; empty.append(doc.createElement("div"), said); empty.lastChild.replaceWith(doc.createElement("section")); empty.lastChild.append(said);
    doc.getElementById("messagePane")?.append(empty);
    if (win.browsingContext.parent?.window && !win.browsingContext.topChromeWindow?.gTabmail) return;
    doc.documentElement.setAttribute("paneless-oe", "pane");
    const top = win.browsingContext.topChromeWindow, el = (t, a, ...k) => OE.el(doc, t, a, ...k), $ = id => doc.getElementById(id);
    const tree = $("folderTree"), pane = $("folderPane"), list = $("threadTree");
    win.customElements.get("thread-row").ROW_HEIGHT = ROW;

    // the original width of the Folders pane, until the user drags the splitter (Thunderbird keeps that width itself)
    try { const s = win.paneLayout.folderPaneSplitter; if (!s.width) s.width = 197; } catch (e) { OE.err("folder pane width", e); }

    // ---- Folders pane: title bar, root row
    const x = fn => el("button", { class: "oe-x", tabindex: "-1", title: "Close", onclick: fn });
    pane.prepend(el("div", { class: "oe-ptitle", id: "oe-folders-title" }, el("span", {}, "Folders"), x(() => { win.paneLayout.folderPaneVisible = false; })));
    const root = el("div", { class: "oe-root" }, el("i", {}), el("span", {}, "Outlook Express"));
    root.addEventListener("mousedown", e => { if (e.button != 0) return; tree.focus(); OE.showRoot(win); e.preventDefault(); });
    root.addEventListener("contextmenu", e => { e.preventDefault(); e.stopPropagation(); UI.open(OE, top, [{ l: "&Open", fn: () => OE.showRoot(win) }, { l: "F&ind...", c: "find.message" }, 0, { l: "P&roperties", off: true }], e); });
    // inside the first mode's own row, before its list: a direct child of the tree would be taken for a folder mode
    const placeRoot = () => { const m = tree.querySelector(":scope > li"); if (m && root.parentNode != m && !OE.plain) m.prepend(root); };
    placeRoot();
    new win.MutationObserver(placeRoot).observe(tree, { childList: true });
    tree.addEventListener("select", () => { if (!win.oeKeep && win.oeRoot) setRoot(win, false); }, true);
    tree.addEventListener("mousedown", e => {
      const r = e.target.closest("li[is=folder-tree-row]");
      if (e.button == 0 && r && win.oeRoot && r == tree.selectedRow && !e.target.closest(".twisty")) { setRoot(win, false); loadCentral(win); }
    });
    tree.addEventListener("keydown", e => {
      if (e.key == "ArrowUp" && !win.oeRoot && tree.selectedIndex == 0) { e.preventDefault(); e.stopPropagation(); OE.showRoot(win); }
      else if (win.oeRoot && ["ArrowDown", "ArrowUp", "ArrowLeft", "ArrowRight"].includes(e.key)) {
        e.preventDefault(); e.stopPropagation();
        if (e.key == "ArrowDown") { setRoot(win, false); if (tree.selectedIndex == 0) loadCentral(win); else tree.selectedIndex = 0; }
      }
    }, true);

    // ---- right-click menus
    tree.addEventListener("contextmenu", e => {
      const r = e.target.closest("li[is=folder-tree-row]") || (e.button != 2 && tree.selectedRow);
      e.preventDefault(); e.stopPropagation();
      if (!r) return;
      const f = S.MailServices.folderLookup.getFolderForURL(r.uri);
      win.oeCtx = f; r.classList.add("oe-target");
      const items = f.isServer ? UI.MENUS.serverContext : UI.MENUS.folderContext;
      UI.open(OE, top, items, e, () => { r.classList.remove("oe-target"); win.setTimeout(() => { if (win.oeCtx == f) win.oeCtx = null; }, 300); });
    }, true);
    list.addEventListener("contextmenu", e => {
      e.preventDefault(); e.stopPropagation();
      if (e.target.closest("thead")) { UI.open(OE, top, UI.MENUS.headerContext, e); return; }
      const row = e.target.closest("tr[is=thread-row]");
      if (row && !list.selectedIndices.includes(row.index)) list.selectedIndex = row.index;
      if (!hdrs(top).length) return;
      const t = folder(top)?.server.type;
      UI.open(OE, top, t == "imap" ? UI.MENUS.messageContextImap : t == "nntp" ? UI.MENUS.newsContext : UI.MENUS.messageContext, e);
    }, true);

    // ---- Contacts pane
    const body = el("div", { class: "oe-contacts-list", tabindex: "0" });
    const title = el("div", { class: "oe-ptitle oe-ptmenu" }, el("span", {}, el("u", {}, "C"), "ontacts"), x(() => { box.hidden = true; split.hidden = true; Services.prefs.setBoolPref("paneless.oe.contacts", false); }));
    const box = el("div", { id: "oe-contacts" }, title, body), split = el("div", { id: "oe-contacts-split" });
    pane.append(split, box);
    box.hidden = split.hidden = !Services.prefs.getBoolPref("paneless.oe.contacts", true);
    box.style.height = Services.prefs.getIntPref("paneless.oe.contactsHeight", 87) + "px";
    OE.toggleContacts = (w, on) => { const a = ctx(w).a3; const b = a?.document.getElementById("oe-contacts"); if (b) { b.hidden = a.document.getElementById("oe-contacts-split").hidden = !on; Services.prefs.setBoolPref("paneless.oe.contacts", on); } };
    title.firstChild.addEventListener("mousedown", e => { e.preventDefault(); UI.open(OE, top, UI.MENUS.contactsContext, title); });
    split.addEventListener("mousedown", e => {
      e.preventDefault();
      const y = e.screenY, h = box.offsetHeight;
      const move = m => { box.style.height = Math.max(40, Math.min(pane.clientHeight - 80, h + y - m.screenY)) + "px"; };
      const up = () => { win.removeEventListener("mousemove", move, true); win.removeEventListener("mouseup", up, true); Services.prefs.setIntPref("paneless.oe.contactsHeight", box.offsetHeight); };
      win.addEventListener("mousemove", move, true); win.addEventListener("mouseup", up, true);
    });
    const contacts = () => {
      const cards = [];
      for (const d of S.MailServices.ab.directories) { try { if (!d.isRemote) cards.push(...d.childCards.filter(c => !c.isMailList)); } catch (e) {} }
      const name = c => c.displayName || [c.firstName, c.lastName].filter(Boolean).join(" ") || c.primaryEmail;
      const all = cards.filter(name).sort((a, b) => name(a).localeCompare(name(b)));
      body.classList.toggle("empty", !all.length);
      if (!all.length) { body.replaceChildren(el("div", { class: "oe-nocontacts" }, "There are no contacts to display. Click on Contacts to create a new contact.")); return; }
      body.replaceChildren(...all.map(c => {
        const r = el("div", { class: "oe-contact" }, el("i", {}), el("span", {}, name(c)));
        r.oeCard = c;
        r.addEventListener("mousedown", () => { for (const o of body.children) o.classList.toggle("selected", o == r); });
        r.addEventListener("dblclick", () => OE.run("contact.mail", top, c));
        r.addEventListener("contextmenu", e => {
          e.preventDefault(); e.stopPropagation(); for (const o of body.children) o.classList.toggle("selected", o == r);
          UI.open(OE, top, UI.MENUS.contactContext.map(i => (i && i.c == "properties" ? { ...i, c: "contact.properties", arg: { card: c } } : i ? { ...i, arg: { card: c } } : 0)), e);
        });
        return r;
      }));
    };
    contacts();
    const topics = ["addrbook-contact-created", "addrbook-contact-updated", "addrbook-contact-deleted", "addrbook-directory-created", "addrbook-directory-deleted"];
    let ct = 0; const later = () => { win.clearTimeout(ct); ct = win.setTimeout(contacts, 200); };
    for (const t of topics) Services.obs.addObserver(later, t);
    win.addEventListener("unload", () => { for (const t of topics) Services.obs.removeObserver(later, t); }, { once: true });
    box.addEventListener("contextmenu", e => { e.preventDefault(); UI.open(OE, top, UI.MENUS.contactsContext, e); });

    // ---- start on the start page ("When starting, go directly to my 'Inbox' folder" is off by default)
    if (!top.oeStarted) {
      top.oeStarted = true;
      win.setTimeout(() => {
        try {
          const inbox = Services.prefs.getBoolPref("paneless.oe.startInInbox", false) && OE.inboxOf(null);
          if (inbox) win.displayFolder(inbox.URI); else OE.showRoot(win);
        } catch (e) { OE.err("start", e); }
      }, 100);
    }
    // the date column is called Received, or Sent in the folders with your own messages
    const heads = () => {
      const b = doc.querySelector("#dateCol button"); if (!b || OE.plain) return;
      const own = win.gFolder && ["SentMail", "Queue", "Drafts"].some(n => flag(win.gFolder, n)), l = own ? "Sent" : "Received";
      if (b.hasAttribute("data-l10n-id")) b.removeAttribute("data-l10n-id");
      if (b.textContent != l) b.textContent = l;
    };
    new win.MutationObserver(heads).observe(list, { subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ["data-l10n-id"] });
    win.addEventListener("folderURIChanged", () => win.setTimeout(heads, 0));
    win.threadPane?.densityChange?.().then(() => { try { win.threadPane.columns = C.getDefaultColumns(win.gFolder); win.threadPane.restoreColumns(); win.threadPane.restoreSortIndicator(); list.reset(); heads(); } catch (e) { OE.err("list", e); } });
    OE.onPlain(() => {
      for (const e of doc.querySelectorAll(".oe-ptitle, .oe-root, #oe-contacts, #oe-contacts-split")) e.remove();
      try { const T = win.customElements.get("thread-row"); T.prototype.fillRow = T.prototype.oeFill; win.threadPane.densityChange().then(() => { win.threadPane.restoreDefaultColumns(); list.reset(); }); } catch (e) {}
    });
  });

  OE.registerCommand("contact.mail", (win, a) => { const c = a?.card || a; if (c?.primaryEmail) OE.run("message.new", win, S.MailServices.headerParser.makeMimeAddress(c.displayName, c.primaryEmail)); }, () => true);
  OE.registerCommand("contact.delete", (win, a) => {
    const c = a?.card; if (!c) return;
    if (OE.messageBox(win, { text: "Are you sure you want to delete this contact from your Address Book?", icon: "warning", buttons: ["&Yes", "&No"] }) != 0) return;
    for (const d of S.MailServices.ab.directories) if (d.UID == c.directoryUID) d.deleteCards([c]);
  }, () => true);

  // ---- self-check of the three-pane page
  OE.check3Pane = a3 => {
    const d = a3.document, need = ["folderPane", "folderTree", "threadTree", "threadPane", "messagePane", "accountCentralBrowser", "threadPaneRowTemplate"];
    for (const id of need) if (!d.getElementById(id)) return id + " missing";
    if (!d.querySelector("#folderTree li[is=folder-tree-row] > .container > .name")) return "folder rows changed";
    if (!a3.customElements.get("thread-row")?.prototype.oeFill) return "message rows changed";
    if (a3.oeRowErr) return "message row: " + a3.oeRowErr;
    if (!a3.threadPane?.columns?.some(c => c.id == "senderCol") || typeof a3.displayFolder != "function") return "message list changed";
    return "";
  };
}
