/* PANELESS Outlook Express: what a command acts on. ctx(win) for the main, message and compose windows. */
export function ctx(win) {
  const href = win?.location?.href || "";
  if (href.startsWith("chrome://messenger/content/messenger.xhtml")) {
    let a3 = null, am = null;
    try {                                                        // no tab yet while the window is being built
      const tab = win.gTabmail;
      a3 = tab?.currentAbout3Pane || null;
      am = a3 ? a3.messageBrowser?.contentWindow : tab?.currentAboutMessage;
    } catch (e) {}
    return { kind: "main", win, a3, am: am || null, ctl: (a3 || am)?.commandController || null };
  }
  if (href.startsWith("chrome://messenger/content/messageWindow.xhtml")) {
    const am = win.messageBrowser?.contentWindow || null;
    return { kind: "message", win, a3: null, am, ctl: am?.commandController || null };
  }
  if (href.startsWith("chrome://messenger/content/messengercompose/")) return { kind: "compose", win, a3: null, am: null, ctl: null };
  return { kind: "", win, a3: null, am: null, ctl: null };
}
/** Whether Thunderbird's message command can run now / run it. */
export const can = (win, cmd) => { const c = ctx(win).ctl; return !!c && c.supportsCommand(cmd) && !!c.isCommandEnabled(cmd); };
export const go = (win, cmd, ...a) => { if (can(win, cmd)) ctx(win).ctl.doCommand(cmd, ...a); };
/** The folder shown (null on the start page). */
export function folder(win) {
  const c = ctx(win);
  if (c.a3) return c.a3.oeCtx || (c.a3.oeRoot ? null : c.a3.gFolder || null);       // oeCtx: the folder that was right-clicked
  return c.am?.gFolder || null;
}
/** The selected headers. */
export function hdrs(win) {
  const c = ctx(win);
  try {
    if (c.a3) return c.a3.gDBView?.numSelected ? c.a3.gDBView.getSelectedMsgHdrs() : [];
    return c.am?.gMessage ? [c.am.gMessage] : [];
  } catch (e) { return []; }
}
export const isMail = win => { const f = folder(win); return !!f && !f.isServer; };
export const isImap = f => f?.server?.type == "imap";
export const flag = (f, name) => !!f && f.isSpecialFolder(Ci.nsMsgFolderFlags[name], true);
