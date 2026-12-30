// Folder and message dialogs, Show/Hide IMAP folders, newsgroup subscriptions (oedialogs/, dialogs/folders.mjs).
import { use, main, modal, single, pane, folderOf } from "chrome://paneless-oe/content/dialogs/open.sys.mjs";
export function init(OE) {
  use(OE);
  OE.registerCommand("folder.choose", (win, a) => { const r = modal(win, "folders-choose", { ...a, owner: main(win) }); return r?.result || null; });
  OE.registerCommand("folder.new", (win, a) => modal(win, "folders-create", { folder: folderOf(win, a), owner: main(win) }, () => pane(win)?.folderPane.newFolder(folderOf(win, a))), win => folderOf(win)?.server.type != "nntp");
  OE.registerCommand("folder.properties", (win, a) => { const f = folderOf(win, a); if (f) single(win, "folders-props", { folder: f }, () => pane(win)?.folderPane.editFolder(null, f)); }, win => !!folderOf(win));
  const has = t => OE.S.MailServices.accounts.allServers.some(s => s.type == t), sub = win => main(win).MsgSubscribe?.();
  OE.registerCommand("folder.imap", (win, a) => single(win, "folders-imap", { server: a?.server || folderOf(win, a)?.server }, sub), () => has("imap"));
  OE.registerCommand("news.groups", (win, a) => single(win, "folders-newsgroups", { server: folderOf(win, a)?.server }, sub), () => has("nntp"));
  OE.registerCommand("message.properties", (win, a) => { if (a?.hdr) single(win, "folders-message", { hdr: a.hdr, uri: a.uri, page: a.page, win }, () => {}); });
}
