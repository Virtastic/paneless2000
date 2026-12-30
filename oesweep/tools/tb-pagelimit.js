// openTab("contentTab") may show only the listed settings pages in our window; every other address stays with Thunderbird
// usage: tb-pagelimit.js address...
const tm = win.document.getElementById("tabmail"), out = [];
const pages = () => [...Services.wm.getEnumerator("paneless-oe:page")];
for (const u of args) {
  const n = tm.tabInfo.length; let e = ""; try { tm.openTab("contentTab", { url: u }); } catch (x) { e = " " + x; } await sleep(900);
  const w = pages(); out.push(u + " -> " + (w.length ? "our window: " + w.map(x => x.document.title + " " + x.document.getElementById("page").currentURI.spec) : tm.tabInfo.length > n ? "Thunderbird tab" : "nothing") + e);
  for (const x of w) x.close(); while (tm.tabInfo.length > 1) tm.closeTab(tm.tabInfo.at(-1)); await sleep(150);
}
win.openDialog(OE.BASE + "win/page.xhtml", "_blank", "chrome,dialog=yes", { url: "file:///etc/hostname", key: "x", args: {}, tab: { browser: {}, mode: {} }, OE }); await sleep(800);
out.push("page.js with file: -> windows open: " + pages().length); return out.join("\n");
