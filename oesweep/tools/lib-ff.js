const wins = () => [...Services.wm.getEnumerator(null)];
const nav = async (u, w = win) => { const b = w.gBrowser.selectedBrowser; w.gBrowser.fixupAndLoadURIString(u, { triggeringPrincipal: Services.scriptSecurityManager.getSystemPrincipal() }); await sleep(300); for (let i = 0; i < 60 && w.gBrowser.selectedTab.hasAttribute("busy"); i++) await sleep(100); await sleep(300); };
const waitWin = async (re, ms = 8000) => { for (let t = 0; t < ms; t += 100) { const w = wins().find(w => re.test(w.location.href)); if (w) { await sleep(300); return w; } await sleep(100); } return null; };
const click = e => { const w = e.ownerDocument.defaultView; w.setTimeout(() => e.doCommand ? e.doCommand() : e.click(), 0); };
