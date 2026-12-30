/* PANELESS Outlook Express: the commands behind the menus and toolbars of the main and message windows.
 * Mail is only ever changed through Thunderbird's own commands; this file adds Outlook Express's questions in front of them. */
import { ctx, can, go, folder, hdrs, isMail, isImap, flag } from "chrome://paneless-oe/content/oe-ctx.sys.mjs";
import { UI } from "chrome://paneless-oe/content/oe-ui.sys.mjs";

export function init(OE) {
  const { S } = OE, F = Ci.nsMsgFolderFlags, V = Ci.nsMsgViewCommandType;
  const reg = (id, fn, en, o) => OE.registerCommand(id, fn, en, o);
  const tb = (id, cmd, o) => reg(id, win => go(win, cmd), win => can(win, cmd), o);
  const ask = (win, text) => OE.messageBox(win, { text, icon: "warning", buttons: ["&Yes", "&No"], def: 0 }) == 0;
  const msgWindow = win => win.msgWindow || S.MailServices.mailSession.topmostMsgWindow;
  // Thunderbird asks its own question for these; ours replaces it for the length of one call
  const quiet = (pref, fn) => {
    const old = Services.prefs.getBoolPref(pref, true);
    Services.prefs.setBoolPref(pref, false);
    try { return fn(); } finally { Services.prefs.setBoolPref(pref, old); }
  };

  // ---- accounts present?
  const hasIdentity = () => S.MailServices.accounts.allIdentities.length > 0;
  OE.newAccount = (win, type = "mail") => {
    if (OE.has("account.new")) return OE.run("account.new", win, { type });
    const w = Services.wm.getMostRecentWindow("mail:3pane");
    return (w || win).openAccountHub?.();
  };
  OE.needAccount = win => {
    if (hasIdentity()) return true;
    if (OE.messageBox(win, { text: "You do not have any accounts configured for sending e-mail. Would you like to set up a mail account now?", icon: "question", buttons: ["&Yes", "&No"] }) == 0)
      OE.newAccount(win);
    return false;
  };

  // ---- new, open, save, print
  reg("message.new", (win, to) => {
    if (!OE.needAccount(win)) return;
    const f = folder(win);
    const id = f && !f.isServer && f.server.type != "none" ? S.MailServices.accounts.getFirstIdentityForServer(f.server) : S.MailServices.accounts.defaultAccount?.defaultIdentity;
    const fields = Cc["@mozilla.org/messengercompose/composefields;1"].createInstance(Ci.nsIMsgCompFields);
    if (typeof to == "string") fields.to = to;
    const p = Cc["@mozilla.org/messengercompose/composeparams;1"].createInstance(Ci.nsIMsgComposeParams);
    p.composeFields = fields; p.type = Ci.nsIMsgCompType.New; p.format = Ci.nsIMsgCompFormat.Default;
    p.identity = id || S.MailServices.accounts.allIdentities[0];
    S.MailServices.compose.OpenComposeWindowWithParams(null, p);
  });
  reg("news.new", win => OE.run("message.new", win), () => S.MailServices.accounts.allServers.some(s => s.type == "nntp"));
  reg("stationery.webpage", win => OE.run("message.new", win));
  reg("message.open", win => {
    const f = folder(win);
    // drafts and unsent messages open in the compose window, as in Outlook Express
    if (flag(f, "Drafts") && can(win, "cmd_editDraftMsg")) return go(win, "cmd_editDraftMsg");
    if (flag(f, "Queue") && can(win, "cmd_editAsNew") && OE.editUnsent) return OE.editUnsent(win);
    for (const h of hdrs(win).slice(0, 10)) S.MailUtils.openMessageInNewWindow(h, ctx(win).a3?.gViewWrapper);
  }, win => ctx(win).kind == "main" && hdrs(win).length > 0);
  tb("message.saveas", "cmd_saveAsFile");
  reg("message.print", win => win.goDoCommand("cmd_print"), win => hdrs(win).length > 0);
  tb("view.source", "cmd_viewPageSource");

  // ---- reply, forward
  // "Reply to messages using the format in which they were sent" (Options > Send, on by default): the other format than the account's
  // when the message on show is of the other kind (Thunderbird's Shift+Reply)
  const other = win => {
    if (!Services.prefs.getBoolPref("paneless.oe.sameFormat", true)) return undefined;
    try {
      const h = hdrs(win), am = ctx(win).am, d = am?.getMessagePaneBrowser?.()?.contentDocument;
      if (h.length != 1 || !d?.body || am.gMessage?.messageKey != h[0].messageKey) return undefined;
      const text = d.querySelector(".moz-text-plain, .moz-text-flowed"), html = d.querySelector(".moz-text-html") || (!text && d.body.childElementCount);
      if (!text && !html) return undefined;
      const id = S.MailUtils.getIdentityForHeader(h[0])[0] || S.MailServices.accounts.defaultAccount?.defaultIdentity;
      return !!html != !!id?.composeHtml ? { shiftKey: true } : undefined;
    } catch (e) { return undefined; }
  };
  // the real Message menu has these only in a newsgroup (refs/freeemailtutorials-oeBlockSender.gif)
  const notNews = win => (folder(win) || hdrs(win)[0]?.folder)?.server?.type != "nntp";
  // and it leaves out what no account can use (refs/ntnu-oe-setup1.jpg: the Tools menu before there is an account)
  const NEED = { "news.headers": ["nntp"], "news.groups": ["nntp"], "mark.catchup": ["nntp"], "folder.imap": ["imap"], "sync.folder": ["imap", "nntp"], "offline.message": ["imap", "nntp"] };
  OE.menuHidden = i => {
    const need = NEED[i.c || i.sub?.[0]?.c];
    try { return !!need && !S.MailServices.accounts.allServers.some(s => need.includes(s.type)); } catch (e) { return false; }
  };
  const withAccount = cmd => win => { if (OE.needAccount(win)) go(win, cmd, cmd == "cmd_forwardAttachment" ? undefined : other(win)); };
  for (const [id, cmd] of [["message.reply", "cmd_replySender"], ["message.replyall", "cmd_replyall"], ["message.replygroup", "cmd_replyGroup"],
    ["message.forward", "cmd_forwardInline"], ["message.forwardattach", "cmd_forwardAttachment"]])
    reg(id, withAccount(cmd), win => hdrs(win).length > 0 && (hasIdentity() ? can(win, cmd) : hdrs(win).length == 1 && !cmd.includes("Group")), cmd.includes("Group") ? { hidden: notNews } : undefined);

  // ---- delete, move, copy
  reg("message.delete", win => {
    const list = hdrs(win), c = ctx(win), f = folder(win) || list[0]?.folder;
    if (!list.length || !can(win, "cmd_deleteMessage")) return;
    const inTrash = list.some(h => h.folder.isSpecialFolder(F.Trash, true));
    if (inTrash && !ask(win, "Are you sure you want to permanently delete these message(s)?")) return;
    const collapsed = c.a3 && c.a3.gDBView.numSelected > c.a3.gDBView.selection.count;
    if (collapsed && !ask(win, "Messages in the selected collapsed conversations will also be deleted.  Do you wish to continue?")) return;
    quiet("mail.warn_on_delete_from_trash", () => quiet("mail.warn_on_collapsed_thread_operation", () => go(win, "cmd_deleteMessage")));
  }, win => hdrs(win).length > 0 && can(win, "cmd_deleteMessage"));
  const treeFocused = win => { const a = ctx(win).a3; return !!a && win.document.activeElement == a.frameElement && a.document.activeElement?.id == "folderTree"; };
  reg("delete.any", win => OE.run(treeFocused(win) ? "folder.delete" : "message.delete", win), win => OE.enabled(treeFocused(win) ? "folder.delete" : "message.delete", win));
  reg("delete.permanent", win => {
    if (treeFocused(win)) return OE.run("folder.delete", win);
    if (ask(win, "Are you sure you want to permanently delete these message(s)?"))
      quiet("mail.warn_on_shift_delete", () => quiet("mail.warn_on_collapsed_thread_operation", () => go(win, "cmd_shiftDeleteMessage")));
  }, win => OE.enabled("delete.any", win));
  reg("message.undelete", win => go(win, "cmd_deleteMessage"), win => {   // only for IMAP accounts that mark messages as deleted
    const f = folder(win); if (!isImap(f) || f.server.QueryInterface(Ci.nsIImapIncomingServer).deleteModel != 0) return false;
    return hdrs(win).some(h => h.flags & Ci.nsMsgMessageFlags.IMAPDeleted);
  });
  const choose = (win, copy) => {
    const n = hdrs(win).length;
    return OE.run("folder.choose", win, { title: copy ? "Copy" : "Move", text: copy ? "Copy the item(s) to the selected folder:" : "Move the item(s) to the selected folder:", folder: folder(win), count: n });
  };
  const transfer = copy => async win => {
    const list = hdrs(win), to = await choose(win, copy);
    if (!to || !list.length) return;
    const by = new Map();                                       // a search view may hold messages of several folders
    for (const h of list) by.set(h.folder.URI, [...(by.get(h.folder.URI) || []), h]);
    for (const l of by.values()) {
      if (l[0].folder.URI == to.URI) continue;
      S.MailServices.copy.copyMessages(l[0].folder, l, to, !copy, null, msgWindow(win), true);
    }
  };
  reg("message.moveto", transfer(false), win => OE.has("folder.choose") && can(win, "cmd_moveMessage"));
  reg("message.copyto", transfer(true), win => OE.has("folder.choose") && hdrs(win).length > 0);

  // ---- mark
  tb("mark.read", "cmd_markAsRead"); tb("mark.unread", "cmd_markAsUnread"); tb("mark.conversation", "cmd_markThreadAsRead");
  tb("mark.all", "cmd_markAllRead");
  reg("mark.catchup", win => go(win, "cmd_markAllRead"), win => folder(win)?.server?.type == "nntp");
  reg("message.flag", win => go(win, "cmd_markAsFlagged"), win => can(win, "cmd_markAsFlagged"), { checked: win => !!hdrs(win)[0]?.isFlagged });
  const thread = (win, bit) => { const h = hdrs(win)[0]; const t = h && h.folder.msgDatabase.getThreadContainingMsgHdr(h); return !!t && !!(t.flags & bit); };
  reg("mark.watch", win => go(win, "cmd_watchThread"), win => hdrs(win).length > 0 && can(win, "cmd_watchThread"), { checked: win => thread(win, Ci.nsMsgMessageFlags.Watched) });
  reg("mark.ignore", win => { const a = ctx(win).a3; a ? a.gDBView.doCommand(V.toggleThreadKilled) : go(win, "cmd_killThread"); },
    win => !!ctx(win).a3 && hdrs(win).length > 0, { checked: win => thread(win, Ci.nsMsgMessageFlags.Ignored) });

  // ---- go
  tb("go.next", "cmd_nextMsg"); tb("go.previous", "cmd_previousMsg"); tb("go.nextunread", "cmd_nextUnreadMsg"); tb("go.nextunreadthread", "cmd_nextUnreadThread");
  const show = (win, f) => { const a = ctx(win).a3; if (a && f) { OE.leaveRoot?.(a); a.displayFolder(f.URI); } };
  OE.showFolder = show;
  reg("go.nextunreadfolder", win => {
    const a = ctx(win).a3, rows = [...a.folderTree.rows].filter(r => r.uri), at = a.oeRoot ? -1 : rows.indexOf(a.folderTree.selectedRow);
    for (let i = 1; i <= rows.length; i++) {
      const f = S.MailServices.folderLookup.getFolderForURL(rows[(at + i + rows.length) % rows.length].uri);
      if (f && !f.isServer && f.getNumUnread(false) > 0) { show(win, f); return; }
    }
  }, win => !!ctx(win).a3);
  reg("go.folder", async win => show(win, await OE.run("folder.choose", win, { title: "Go to Folder", text: "Select the folder to go to:", folder: folder(win) })), win => !!ctx(win).a3 && OE.has("folder.choose"));
  OE.inboxOf = f => {
    const servers = f && f.server.type != "none" ? [f.server] : [S.MailServices.accounts.defaultAccount?.incomingServer, S.MailServices.accounts.localFoldersServer];
    for (const s of servers) { const i = s?.rootFolder.getFolderWithFlags(F.Inbox); if (i) return i; }
    return null;
  };
  reg("go.inbox", win => show(win, OE.inboxOf(folder(win))), win => !!ctx(win).a3);

  // ---- folders
  const canEdit = f => !!f && !f.isServer && f.canRename;
  if (!OE.has("folder.new")) reg("folder.new", win => ctx(win).a3.folderPane.newFolder(folder(win) || S.MailServices.accounts.localFoldersServer.rootFolder), win => !!ctx(win).a3);
  reg("folder.rename", win => {
    const a = ctx(win).a3, f = folder(win), v = { value: f.localizedName, text: "&Name:", title: "Rename Folder" };
    OE.input(win, v);
    const name = v.result?.trim();
    if (!name || name == f.name) return;
    const parent = f.parent, shown = a.gFolder == f; f.rename(name, msgWindow(win));
    // the row is replaced: show the folder under its new name, not the one above it
    let n = 0; const t = shown && win.setInterval(() => { const g = parent?.subFolders?.find(x => x.name == name); if (g) a.displayFolder(g.URI); if (g || ++n > 20) win.clearInterval(t); }, 250);
  }, win => !!ctx(win).a3 && canEdit(folder(win)));
  reg("folder.move", async win => {
    const f = folder(win), to = await OE.run("folder.choose", win, { title: "Move", text: "Move the folder to the selected folder:", folder: f });
    if (to && to != f && to != f.parent && !f.isAncestorOf(to)) S.MailServices.copy.copyFolder(f, to, f.server == to.server, null, msgWindow(win));
  }, win => !!ctx(win).a3 && OE.has("folder.choose") && canEdit(folder(win)));
  reg("folder.delete", win => {                                  // Thunderbird asks; its wording comes from locale/*.properties
    const f = folder(win);
    if (f.server.type == "nntp" && OE.leaveGroup) return OE.leaveGroup(win);      // a newsgroup is not deleted, one unsubscribes from it
    if (!f.deletable) { OE.messageBox(win, { text: "This is a special folder and cannot be deleted.", icon: "error" }); return; }
    ctx(win).a3.folderPane.deleteFolder(f);
  }, win => !!ctx(win).a3 && !!folder(win) && !folder(win).isServer);
  reg("folder.compact", win => folder(win).compact(null, msgWindow(win)), win => !!ctx(win).a3 && isMail(win) && folder(win).canCompact);
  reg("folder.compactall", win => (folder(win) || S.MailServices.accounts.localFoldersServer.rootFolder).rootFolder.compactAll(null, msgWindow(win)), win => !!ctx(win).a3);
  const trashOf = win => { const f = folder(win); for (const r of [f?.rootFolder, S.MailServices.accounts.localFoldersServer.rootFolder]) { const t = r?.getFolderWithFlags(F.Trash); if (t) return t; } return null; };
  reg("folder.emptytrash", win => {
    if (!ask(win, "Are you sure you want to permanently delete the contents of the 'Deleted Items' folder?")) return;
    trashOf(win).emptyTrash(null);
  }, win => { const t = !!ctx(win).a3 && trashOf(win); return !!t && (t.getTotalMessages(true) > 0 || t.hasSubFolders); });
  reg("folder.emptyjunk", win => {
    if (!ask(win, "Are you sure you want to permanently delete the contents of the 'Junk Mail' folder?")) return;
    const j = folder(win), list = [...j.messages];
    if (list.length) j.deleteMessages(list, msgWindow(win), true, false, null, false);
  }, win => flag(folder(win), "Junk") && folder(win).getTotalMessages(false) > 0, { hidden: win => !flag(folder(win), "Junk") });
  reg("folder.purge", win => folder(win).compact(null, msgWindow(win)), win => { const f = folder(win); return !!ctx(win).a3 && isImap(f) && !f.isServer && f.server.QueryInterface(Ci.nsIImapIncomingServer).deleteModel == 0; });
  reg("properties", win => {
    if (treeFocused(win) || !hdrs(win).length) return folder(win) && OE.run("folder.properties", win, { folder: folder(win) });
    return OE.run("message.properties", win, { hdr: hdrs(win)[0] });
  }, win => (treeFocused(win) || !hdrs(win).length ? !!folder(win) && OE.has("folder.properties") : OE.has("message.properties")));
  reg("account.default", win => { S.MailServices.accounts.defaultAccount = S.MailServices.accounts.findAccountForServer(folder(win).server); },
    win => { const s = folder(win)?.server; return !!s && s.type != "none" && S.MailServices.accounts.findAccountForServer(s) != S.MailServices.accounts.defaultAccount; });
  reg("account.remove", win => {
    const s = folder(win).server;
    if (ask(win, `Are you sure you want to delete the '${s.prettyName}' Account?`)) {
      const a = S.MailServices.accounts.findAccountForServer(s);
      OE.run("root.show", win);
      S.MailServices.accounts.removeAccount(a, false);          // the mail files stay on the disk
    }
  }, win => { const s = folder(win)?.server; return !!s && !["none", "im"].includes(s.type); });
  reg("folder.resetlist", win => { const s = folder(win).server; s.performExpand(msgWindow(win)); }, win => isImap(folder(win)));

  // ---- view
  const vw = win => ctx(win).a3?.gViewWrapper;
  reg("view.group", win => { const v = vw(win); v.showThreaded = !v.showThreaded; ctx(win).a3.threadPane.updateListRole?.(!v.showThreaded); }, win => isMail(win) && !!vw(win), { checked: win => !!vw(win)?.showThreaded });
  const filter = (win, unread, ign) => { const v = vw(win); v.showUnreadOnly = unread; if (!!v.showIgnored == !!ign) v.showIgnored = !ign; };
  UI.registerDyn("currentview", win => {
    const v = vw(win), on = !!v && isMail(win), un = !!v?.showUnreadOnly, off = !on;
    return { before: [
      { l: "Show &All Messages", p: "Shows all messages in the currently selected folder.", off, r: 1, on: on && !un, fn: w => filter(w, false, false) },
      { l: "Hide &Read Messages", p: "Hides read messages in the currently selected folder.", off, r: 1, on: on && un && !!v.showIgnored, fn: w => filter(w, true, false) },
      { l: "Hide Read or &Ignored Messages", p: "Hides read or ignored messages in the currently selected folder.", off, r: 1, on: on && un && !v.showIgnored, fn: w => filter(w, true, true) },
      0], after: UI.MENUS.currentview };
  });
  const SORT = [["priorityCol", "&Priority"], ["attachmentCol", "&Attachment"], ["flaggedCol", "&Flag"], ["senderCol", "F&rom"], ["recipientCol", "&To"], ["subjectCol", "&Subject"], ["dateCol", "R&eceived"], ["receivedCol", "Recei&ved"], ["sizeCol", "Si&ze"]];
  const sortBy = (win, id) => { const a = ctx(win).a3; if (a.sortController.sortThreadPane(id)) a.threadPane.restoreSortIndicator(); };
  UI.registerDyn("sortby", win => {
    const a = ctx(win).a3, ok = isMail(win) && !!a?.gViewWrapper?.dbView;
    const cols = ok ? a.threadPane.columns : [];
    const cur = ok ? a.gViewWrapper.primarySortColumnId : "";
    return SORT.filter(([id]) => (ok ? cols.some(c => c.id == id && !c.hidden) : !/recipient|received|size/.test(id)))
      .map(([id, l]) => ({ l: id == "dateCol" && flag(folder(win), "SentMail") ? "S&ent" : l, r: 1, on: cur == id, off: !ok, fn: w => sortBy(w, id) }));
  });
  reg("sort.color", win => sortBy(win, "tagsCol"), win => isMail(win) && hdrs(win) && !!vw(win));
  for (const [id, up] of [["sort.ascending", true], ["sort.descending", false]])
    reg(id, win => { const s = ctx(win).a3.sortController; up ? s.sortAscending() : s.sortDescending(); ctx(win).a3.threadPane.restoreSortIndicator(); }, win => isMail(win) && !!vw(win)?.dbView,
      { checked: win => (vw(win)?.dbView ? !!vw(win).isSortedAscending == up : false) });
  const open = (win, yes) => { const t = ctx(win).a3.threadTree; for (const i of t.selectedIndices) yes ? t.expandRowAtIndex(i) : t.collapseRowAtIndex(i); };
  const container = (win, wantOpen) => { const v = ctx(win).a3?.gDBView; return !!v && !!vw(win)?.showThreaded && (ctx(win).a3.threadTree.selectedIndices || []).some(i => v.isContainer(i) && v.isContainerOpen(i) != wantOpen); };
  reg("view.expand", win => open(win, true), win => container(win, true));
  reg("view.collapse", win => open(win, false), win => container(win, false));
  reg("view.stop", win => win.goDoCommand?.("cmd_stop"), win => !!win.document.getElementById("statusbar-icon") && UI.busy?.(win));
  reg("view.refresh", win => {
    const f = folder(win);
    if (!f) return ctx(win).a3 && OE.refreshStart?.(win);
    if (f.isServer) return f.server.type != "none" && f.server.performExpand(msgWindow(win));
    return f.server.type == "none" ? ctx(win).a3.threadTree.invalidate() : f.updateFolder(msgWindow(win));
  }, win => !!ctx(win).a3);

  // ---- offline, exit, windows
  reg("app.offline", win => {
    const w = win.MailOfflineMgr ? win : Services.wm.getMostRecentWindow("mail:3pane");
    if (w?.MailOfflineMgr) w.MailOfflineMgr.toggleOfflineStatus(); else Services.io.offline = !Services.io.offline;
  }, () => true, { checked: () => Services.io.offline });
  reg("app.exit", win => Services.startup.quit(Ci.nsIAppStartup.eAttemptQuit));
  reg("identity.logoff", win => OE.run("app.exit", win));
  reg("window.close", win => win.close());
  reg("sync.folder", win => folder(win).downloadAllForOffline(null, msgWindow(win)), win => isMail(win) && ["imap", "nntp"].includes(folder(win).server.type) && !Services.io.offline);
  reg("sync.all", win => {
    for (const s of S.MailServices.accounts.allServers) {
      if (!["imap", "nntp"].includes(s.type)) continue;
      for (const f of s.rootFolder.descendants) if (f.getFlag(F.Offline)) { try { f.downloadAllForOffline(null, msgWindow(win)); } catch (e) { OE.err("sync " + f.URI, e); } }
    }
    OE.run("sendrecv.all", win);
  }, () => !Services.io.offline && S.MailServices.accounts.allServers.some(s => ["imap", "nntp"].includes(s.type)));
  const imapFolder = win => isMail(win) && ["imap", "nntp"].includes(folder(win).server.type);
  reg("sync.set.all", win => folder(win).setFlag(F.Offline), imapFolder, { checked: win => folder(win)?.getFlag(F.Offline) });
  reg("sync.set.headers", win => folder(win).clearFlag(F.Offline), imapFolder, { checked: win => !folder(win)?.getFlag(F.Offline) });
  reg("offline.message", win => ctx(win).a3.gDBView.doCommand(V.downloadSelectedForOffline), win => !!ctx(win).a3 && imapFolder(win) && hdrs(win).length > 0);
  reg("news.groups", win => win.MsgSubscribe?.(), () => S.MailServices.accounts.allServers.some(s => s.type == "nntp"));

  // ---- edit
  const edit = cmd => win => win.goDoCommand(cmd);
  const canEditCmd = cmd => win => { const c = win.document.commandDispatcher.getControllerForCommand(cmd); return !!c && c.isCommandEnabled(cmd); };
  for (const [id, cmd] of [["edit.cut", "cmd_cut"], ["edit.copy", "cmd_copy"], ["edit.paste", "cmd_paste"], ["edit.selectall", "cmd_selectAll"], ["edit.undo", "cmd_undo"]])
    reg(id, edit(cmd), canEditCmd(cmd));
  reg("find.next", win => win.goDoCommand("cmd_findAgain"), win => hdrs(win).length > 0);

  // ---- help
  const web = (id, url) => reg(id, win => Cc["@mozilla.org/uriloader/external-protocol-service;1"].getService(Ci.nsIExternalProtocolService).loadURI(Services.io.newURI(url)));
  // PANELESS's own programs, when they are installed; the web page otherwise
  const prog = (id, exe, args, url) => reg(id, () => {
    const f = Cc["@mozilla.org/file/local;1"].createInstance(Ci.nsIFile);
    f.initWithPath(exe);
    if (f.exists() && f.isExecutable()) { const p = Cc["@mozilla.org/process/util;1"].createInstance(Ci.nsIProcess); p.init(f); p.runw(false, args, args.length); return; }
    Cc["@mozilla.org/uriloader/external-protocol-service;1"].getService(Ci.nsIExternalProtocolService).loadURI(Services.io.newURI(url));
  });
  prog("help.contents", "/usr/local/bin/paneless-help", ["--index", "e-mail"], "https://support.mozilla.org/products/thunderbird");
  prog("help.windowsupdate", "/usr/local/bin/paneless-windowsupdate", [], "https://support.mozilla.org/products/thunderbird");
  web("help.feedback", "https://connect.mozilla.org/");
  web("help.best", "https://www.google.com/");
  web("help.faq", "https://support.mozilla.org/products/thunderbird/get-started");
  web("help.support", "https://support.mozilla.org/products/thunderbird");
  web("help.news", "https://blog.thunderbird.net/");
  web("help.search", "https://www.google.com/");
  UI.registerDyn("help", () => UI.MENUS.help);
  UI.registerDyn("stationery", () => UI.MENUS.newDrop.map(i => (i ? { ...i } : 0)));
  UI.registerDyn("signup", () => [{ l: "&Hotmail", off: true }]);   // the service no longer takes sign-ups from mail programs
  UI.registerDyn("identities", () => []);
  UI.registerDyn("accounts", win => ({ after: OE.accountItems?.(win) || [] }));
}
