/* PANELESS Outlook Express: commands for newsgroups (Subscribe, Unsubscribe, Cancel Message, Unscramble) and Open in the menu of the
 * folder list. Subscribing and cancelling are Thunderbird's own functions; Cancel Message is offered for one's own articles only. */
import { ctx, folder, hdrs, can, go } from "chrome://paneless-oe/content/oe-ctx.sys.mjs";

export function init(OE) {
  const reg = (id, fn, on, o) => OE.registerCommand(id, fn, on, o);
  const news = f => f?.server?.type == "nntp", group = win => { const f = folder(win); return !!ctx(win).a3 && news(f) && !f.isServer ? f : null; };
  const notNews = win => !news(folder(win) || hdrs(win)[0]?.folder);

  // ---- the folder list
  reg("folder.open", win => { const a = ctx(win).a3, f = folder(win); if (a && f) OE.showFolder(win, f); }, win => !!ctx(win).a3 && !!folder(win));
  const server = f => f.server.QueryInterface(Ci.nsISubscribableServer);
  const isSubscribed = f => { try { return f.server.QueryInterface(Ci.nsINntpIncomingServer).containsNewsgroup(f.name); } catch (e) { return true; } };
  reg("news.subscribe", win => { const f = group(win), s = server(f); s.subscribe(f.name); s.commitSubscribeChanges(); }, win => { const f = group(win); return !!f && !isSubscribed(f); });
  const leave = win => {
    const f = group(win);
    if (OE.messageBox(win, { text: `Are you sure that you want to unsubscribe from '${f.name}'?`, icon: "question", buttons: ["&Yes", "&No"] }) != 0) return;
    if (ctx(win).a3.gFolder == f) OE.showFolder(win, f.server.rootFolder);
    const s = server(f); s.unsubscribe(f.name); s.commitSubscribeChanges();
  };
  reg("news.unsubscribe", leave, win => { const f = group(win); return !!f && isSubscribed(f); });
  OE.leaveGroup = leave;

  // ---- the Message menu of a newsgroup
  reg("news.cancel", win => go(win, "cmd_cancel"), win => can(win, "cmd_cancel"), { hidden: notNews });
  const rot = c => { const b = c <= "Z" ? 65 : 97; return String.fromCharCode((c.charCodeAt(0) - b + 13) % 26 + b); };
  reg("message.rot13", win => {
    const d = ctx(win).am.getMessagePaneBrowser().contentDocument, w = d.createTreeWalker(d.body, 4);           // 4: text only; the message itself stays as it is
    while (w.nextNode()) w.currentNode.data = w.currentNode.data.replace(/[A-Za-z]/g, rot);
  }, win => hdrs(win).length == 1 && !!ctx(win).am?.getMessagePaneBrowser?.()?.contentDocument?.body, { hidden: notNews });
}
