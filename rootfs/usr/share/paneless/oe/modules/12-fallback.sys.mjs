/* PANELESS Outlook Express: stand-ins for the dialogs of the oedialogs package. Every command here opens Thunderbird's own window for the job.
 * Modules load in name order and a later registration wins, so each Outlook Express dialog replaces its stand-in as soon as it exists;
 * if that module cannot load after an update, the command still works. */
export function init(OE) {
  const { S } = OE, reg = (id, fn, en, o) => OE.registerCommand(id, fn, en, o);
  const main = win => (win.openTab && win.toAddressBook ? win : Services.wm.getMostRecentWindow("mail:3pane") || win);
  const call = (name, ...a) => win => { const w = main(win); if (typeof w[name] != "function") throw new Error("Thunderbird has no " + name); return w[name](...a); };
  const accounts = () => S.MailServices.accounts.accounts.length > 0;
  const isMailServer = f => !!f && f.server && f.server.type != "nntp";
  const shown = win => { try { return main(win).tabmail?.currentAbout3Pane?.gFolder || null; } catch (e) { return null; } };

  reg("account.new", call("openAccountHub"));
  reg("tools.accounts", call("MsgAccountManager", null));
  reg("tools.options", call("openPreferencesTab"));
  reg("tools.addressbook", call("toAddressBook"));
  reg("contact.new", call("toAddressBook", ["cmd_createContact"]));
  reg("find.people", call("toAddressBook"));
  reg("find.message", (win, a) => main(win).searchAllMessages(a?.folder), accounts);
  reg("find.infolder", (win, a) => main(win).searchAllMessages(a?.folder || shown(win)), accounts);
  reg("rules.mail", win => main(win).MsgFilters(), win => accounts() && !!shown(win));
  reg("rules.frommessage", (win, a) => { const h = a?.hdr; if (h) main(win).MsgFilters(h.mime2DecodedAuthor || h.author, h.folder); }, win => accounts() && !!shown(win));
  reg("folder.imap", (win, a) => main(win).MsgSubscribe(a?.server?.rootFolder), win => shown(win)?.server?.type == "imap");
  reg("news.groups", (win, a) => main(win).MsgSubscribe(a?.server?.rootFolder), () => S.MailServices.accounts.allServers.some(s => s.type == "nntp"));
  reg("folder.new", (win, a) => main(win).tabmail.currentAbout3Pane.folderPane.newFolder(a?.folder || shown(win)), win => isMailServer(shown(win)));
  for (const id of ["addressbook", "otheraddressbook"]) reg("file.import." + id, call("toImport", "addressBook"));
  for (const id of ["messages", "mailaccount", "newsaccount"]) reg("file.import." + id, call("toImport"));
  for (const id of ["addressbook", "messages"]) reg("file.export." + id, call("toExport"));
  reg("help.about", call("openAboutDialog"));
}
