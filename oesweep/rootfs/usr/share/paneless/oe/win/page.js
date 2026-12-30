/* Paneless 2000: shows one settings page of Thunderbird in a window. The page finds here what it expects of the main window. */
const { url, key, args, tab, OE } = window.arguments[0];
const mail = () => Services.wm.getMostRecentWindow("mail:3pane");
for (const n of ["openAccountHub", "openAccountHubABDialog", "openAccountSetup", "openNewsgroupAccountWizard", "openAccountProvisionerTab", "openAccountSetupTab", "toAddressBook", "MsgAccountManager", "openPreferencesTab", "openOptionsDialog",
  "openAddonsMgr", "openContentTab", "openTab", "toImport", "toExport", "toMessengerWindow", "MsgFilters", "MsgSubscribe", "openLinkExternally", "openLinkIn", "openTrustedLinkIn", "openWebLinkIn", "openAboutSupport", "openAboutDialog", "openSupportURL", "openActivityMgr", "toCalendar", "toChat"])
  if (!(n in window)) window[n] = (...a) => mail()?.[n]?.(...a);
Object.defineProperty(window, "msgWindow", { get: () => mail()?.msgWindow });

const TITLES = [[/^about:preferences/, "Advanced Settings"], [/^about:accountsettings/, "Advanced Account Settings"], [/^about:addons/, "Add-ons"], [/^about:import#export/, "Outlook Express Export"], [/^about:import/, "Outlook Express Import"], [/^about:support/, "Outlook Express Information"], [/^about:certificate/, "Certificate"]];
const waiting = new Set();
let b;
function titled(u) {
  const t = TITLES.find(([re]) => re.test(u || url)); document.title = t ? t[1] : (b?.contentTitle || "Outlook Express");
}
window.oePage = {
  key, tab,
  again(u, a) { if (a.prefs) this.pane(a); else if (key == "about:accountsettings" && b.contentDocument) { a.onLoad?.(null, b); b.contentWindow.onLoad?.(); } else if (u != url) load(u, a); },
  pane(a) { if (a.paneID) b.contentWindow.selectPrefPane(a.paneID, a.scrollPaneTo, a.otherArgs); },
  block(w) { waiting.add(w); document.documentElement.setAttribute("inert", "true"); }, unblock(w) { waiting.delete(w); if (!waiting.size) { document.documentElement.removeAttribute("inert"); b.focus(); } },
};
// a click on the window behind an open dialog brings the dialog forward
window.addEventListener("activate", () => { const w = [...waiting].at(-1); if (w && !w.closed) w.focus(); });
function load(u, a) {
  if (!OE.isPage(u)) { OE.err("page", new Error("refused: " + u)); setTimeout(() => window.close(), 0); return; }      // loaded with system rights: listed settings pages only
  titled(u);
  let done = false; const once = e => { if (done) return; done = true; setTimeout(() => { if (window.closed) return; try { if (a.prefs) oePage.pane(a); a.onLoad?.(e, b); if (a.view) b.contentWindow.loadView?.(a.view); } catch (x) { OE.err("page " + u, x); } }, 0); };
  if (a.prefs) b.addEventListener("paneSelected", once, { once: true });
  else b.addEventListener("pageshow", e => { if (e.target == b.contentDocument && b.currentURI.spec != "about:blank") once(e); }, true);
  b.loadURI(Services.io.newURI(u), { triggeringPrincipal: Services.scriptSecurityManager.getSystemPrincipal() });
}
window.addEventListener("DOMContentLoaded", () => {
  b = tab.browser = document.getElementById("page"); titled();
  b.addEventListener("pagetitlechanged", () => titled(b.currentURI.spec));
  b.addEventListener("DOMWindowClose", e => { e.preventDefault(); window.close(); });
  // links to the Web open in Internet Explorer
  b.addEventListener("click", e => { const l = e.composedTarget?.closest?.("a[href]"); if (l && /^https?:/.test(l.href) && !e.defaultPrevented) { e.preventDefault(); mail().openLinkExternally(l.href); } }, true);
  window.addEventListener("keydown", e => { if (e.key == "Escape" && !e.defaultPrevented) window.close(); });
}, { once: true });
window.addEventListener("load", () => setTimeout(() => load(url, args), 0), { once: true });
window.addEventListener("unload", () => { for (const w of waiting) try { w.close(); } catch (e) {} });
