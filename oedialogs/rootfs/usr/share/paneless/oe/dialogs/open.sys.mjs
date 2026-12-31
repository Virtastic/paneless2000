// Opening the dialogs of oedialogs/: shared by the modules 50-dialogs (accounts, wizard), 52-folders, 54-rules, 55-options.
let OE;
export const use = core => { OE = core; };
const HOST = "chrome://paneless-oe/content/dialogs/host.xhtml";
export const main = win => (win?.document?.documentElement.getAttribute("windowtype") == "mail:3pane" ? win : OE.S.Services.wm.getMostRecentWindow("mail:3pane")) || win;

/** modal dialog; returns the argument object (result in .result) or null after a fallback */
export function modal(win, dlg, arg, fallback, o) {
  const a = { ...arg, dlg };
  OE.openDialog(win, HOST, a, { modal: true, ...o });
  if (a.failed) { OE.log("fallback for " + dlg + ": " + a.failed); fallback?.(win); return null; }
  return a;
}
/** window that stays open beside others (accounts, wizard, address book): one of each */
const open = new Map();
export function single(win, dlg, arg, fallback, o) {
  const old = open.get(dlg); if (old && !old.closed) { old.focus(); return old; }
  const a = { ...arg, dlg, owner: main(win), onfail: e => { open.delete(dlg); OE.log("fallback for " + dlg + ": " + e); fallback?.(win); } };
  const w = OE.openDialog(win, HOST, a, { modal: false, ...o }); open.set(dlg, w); return w;
}
export const pane = win => main(win).document.getElementById("tabmail")?.currentAbout3Pane;
export const folderOf = (win, a) => a?.folder || pane(win)?.gFolder || null;
// What a dialog starts after it has closed must live here: Gecko never calls a timer function that belongs to a closed window.
/** the source of a message, as Thunderbird's own View > Message Source shows it */
export const sourceAfter = (win, uri) => win.setTimeout(() => { const url = OE.S.MailServices.mailSession.ConvertMsgURIToMsgURL(uri, main(win).msgWindow).replace(/type=application\/x-message-display&?/, ""); win.openDialog("chrome://messenger/content/viewSource.xhtml", "_blank", "all,dialog=no", { URL: url }); }, 0);
/** a function of the window win itself */
export const callAfter = (win, name, ...args) => win.setTimeout(() => win[name](...args), 0);
/** shows a folder once the server has it (Newsgroup Subscriptions > Go to) */
export const showAfter = (win, server, path, ms = 800) => win.setTimeout(() => { const f = server.rootFolder.descendants.find(x => decodeURIComponent(x.URI.slice(server.serverURI.length + 1)) == path || x.name == path); if (f) win.document.getElementById("tabmail").currentAbout3Pane?.displayFolder(f.URI); }, ms);
/** a command of the main window win */
export const runAfter = (win, id, arg) => win.setTimeout(() => OE.run(id, win, arg), 0);
