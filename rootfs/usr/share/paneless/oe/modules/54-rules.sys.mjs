// Message Rules, Blocked Senders, Create Rule From Message, Block Sender (oedialogs/, dialogs/rules.mjs and rules.sys.mjs).
import { use, main, modal, single, pane, folderOf } from "chrome://paneless-oe/content/dialogs/open.sys.mjs";
export function init(OE) {
  use(OE);
  const Rules = ChromeUtils.importESModule("chrome://paneless-oe/content/dialogs/rules.sys.mjs"); try { Rules.registerTerm(); } catch (e) { OE.err("rule term", e); }
  (OE.accountAdded ||= []).push(a => Rules.adopt(a.incomingServer));     // rules for all accounts and blocked senders reach a new account too
  const filters = win => main(win).MsgFilters?.(null, null), rules = tab => (win, a) => single(win, "rules", { tab, folder: folderOf(win), ...a }, filters);
  OE.registerCommand("rules.mail", rules(0)); OE.registerCommand("rules.news", rules(1)); OE.registerCommand("rules.blocked", rules(2));
  /** the messages a command is about: those selected in the list, or the one in the window */
  const hdrs = win => { const w = win.gMessage ? win : win.messageBrowser?.contentWindow || pane(win); try { return w?.gDBView?.getSelectedMsgHdrs?.() || (w?.gMessage ? [w.gMessage] : []); } catch (e) { return w?.gMessage ? [w.gMessage] : []; } };
  const sender = h => OE.S.MailServices.headerParser.parseEncodedHeader(h.author, null)[0] || {}, picked = win => hdrs(win).length > 0;
  OE.registerCommand("rules.frommessage", win => { const h = hdrs(win)[0]; if (!h) return; const r = modal(win, "rules-frommessage", { from: sender(h).email || h.mime2DecodedAuthor, owner: main(win) }, filters); if (r?.result) { Rules.save("mail", [...Rules.load("mail"), r.result]); OE.messageBox(win, { text: "The rule was successfully added.", icon: "info" }); } }, picked);
  const block = (win, a, f) => {
    a = [...new Set(a.filter(Boolean))]; if (!a.length) return; const list = Rules.blocked(); for (const m of a) if (!list.some(b => b.a.toLowerCase() == m.toLowerCase())) list.push({ a: m, mail: true, news: true }); Rules.saveBlocked(list);
    const t = a.length == 1 ? `'${a[0]}' has been added to your blocked senders list.  Subsequent messages from this sender will be blocked.\n\nWould you like to remove all messages from this sender from the current folder now?` : "The selected senders have been added to your blocked senders list.  Subsequent messages from these senders will be blocked.\n\nWould you like to remove all messages from these senders from the current folder now?";
    if (!f || f.server.type == "nntp") { OE.messageBox(win, { text: `'${a[0]}' has been added to your blocked senders list.`, icon: "info" }); return; }
    if (OE.messageBox(win, { text: t, icon: "question", buttons: ["&Yes", "&No"], def: 1 }) !== 0) return; const d = [...f.messages].filter(h => a.includes(sender(h).email)); if (d.length) f.deleteMessages(d, main(win).msgWindow, false, false, null, true);
  };
  OE.registerCommand("message.blocksender", win => { const l = hdrs(win); if (l.length) block(win, l.map(h => sender(h).email), l[0].folder); }, picked);
  OE.registerCommand("address.block", (win, a) => { if (a?.email) block(win, [a.email], hdrs(win)[0]?.folder || folderOf(win)); }, () => true);   // the menu of a name in the message header
}
