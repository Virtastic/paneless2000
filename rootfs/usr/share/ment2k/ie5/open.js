/* Open of Internet Explorer 5: the address goes through the Address bar, so it is checked and completed exactly as one typed there */
const w = window.arguments[0], $ = id => document.getElementById(id);
function go() { const t = $("t").value.trim(); if (!t) return; window.close(); w.focus(); w.gURLBar.value = t; w.gURLBar.setPageProxyState?.("invalid"); w.gURLBar.handleCommand(); }
window.addEventListener("load", () => { $("i").src = "file:///usr/share/icons/Win2K/32x32/apps/web-browser.png"; $("t").focus(); $("go").addEventListener("click", go); $("no").addEventListener("click", () => window.close());
  $("br").addEventListener("click", () => { window.close(); w.setTimeout(() => w.BrowserCommands?.openFileWindow ? w.BrowserCommands.openFileWindow() : w.document.getElementById("Browser:OpenFile").doCommand(), 0); });
  window.addEventListener("keydown", e => { if (e.key == "Escape") window.close(); else if (e.key == "Enter" && document.activeElement.localName != "button") { e.preventDefault(); go(); } }); });
