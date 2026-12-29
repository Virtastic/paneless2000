/* The Standard Buttons toolbar of Internet Explorer 5 as the user wants it (View > Toolbars > Customize...). The window for it is ment2k-cpl2 ietoolbar
 * (comctl32's own dialog); here its answer is kept in ment2k.ie.toolbar and drawn. Without that setting nothing is touched: ment2k.cfg's own bar.
 * Firefox's buttons are never moved or taken away, only ordered and hidden by a style sheet (skin/iebar.css), so every one of them is there after Reset. */
const PREF = "ment2k.ie.toolbar", LINKS = "ment2k.ie.links", ADDRESS = "ment2k.ie.addressbar", XUL = "http://www.mozilla.org/keymaster/gatekeeper/there.is.only.xul";
const OWN = { back: "back-button", forward: "forward-button", stop: "stop-button", refresh: "reload-button", home: "home-button", search: "ment2k-search-button",
  favorites: "ment2k-favorites-button", history: "ment2k-history-button", mail: "ment2k-mail-button", print: "print-button" };
const DEFAULT = ["back", "forward", "stop", "refresh", "home", "-", "search", "favorites", "history", "-", "mail", "print"];
const NAMES = { refresh: "Refresh", print: "Print", stop: "Stop", home: "Home", back: "Back", forward: "Forward" };
let watching = false;

function state() {
  let s; try { s = JSON.parse(Services.prefs.getStringPref(PREF, "")); } catch (e) { return null; }
  if (!s || typeof s != "object") return null;
  const known = new Set([...DEFAULT, "full", "size", "cut", "copy", "paste"]);
  return { buttons: Array.isArray(s.buttons) ? s.buttons.filter(k => known.has(k)) : DEFAULT, set: Array.isArray(s.buttons),
    text: ["under", "right", "none"].includes(s.text) ? s.text : "right", icons: s.icons == "large" ? "large" : "small" };
}
/** the buttons Firefox has no counterpart for in the bar */
const MORE = {
  full: ["Full Screen", w => w.document.getElementById("View:FullScreen").doCommand()], size: ["Size", null],
  cut: ["Cut", w => w.goDoCommand("cmd_cut")], copy: ["Copy", w => w.goDoCommand("cmd_copy")], paste: ["Paste", w => w.goDoCommand("cmd_paste")],
};
function extra(win, k, sizes, build) {
  const b = win.document.createElementNS(XUL, "toolbarbutton");
  b.id = "ment2k-" + k + "-button"; b.className = "toolbarbutton-1"; b.setAttribute("label", MORE[k][0]); b.setAttribute("tooltiptext", MORE[k][0]);
  if (k == "size") { b.setAttribute("type", "menu"); const p = win.document.createElementNS(XUL, "menupopup"); build(win, p, sizes); b.append(p); }
  else b.addEventListener("command", ev => { ev.stopPropagation(); MORE[k][1](win); });
  return b;
}
export function draw(win, sizes, build) {
  const doc = win.document, tb = doc.getElementById("ment2k-buttons-bar"); if (!tb) return;
  const s = state(), plain = !s || !s.set && s.text == "right" && s.icons == "small";
  for (const n of [...tb.querySelectorAll("[ment2k-extra]")]) n.remove();
  for (const id of Object.values(OWN)) { const n = doc.getElementById(id); if (n) { n.style.removeProperty("--ment2k-order"); n.removeAttribute("ment2k-off"); n.removeAttribute("ment2k-pic"); } }
  for (const a of ["text", "icons"]) if (plain) tb.removeAttribute("ment2k-" + a); else tb.setAttribute("ment2k-" + a, s[a]);
  const links = doc.getElementById("personal-bookmarks"); if (links) links.toggleAttribute("ment2k-off", !Services.prefs.getBoolPref(LINKS, true));
  const nav = doc.getElementById("nav-bar"), a = Services.prefs.getBoolPref(ADDRESS, true), l = Services.prefs.getBoolPref(LINKS, true); if (nav) { if (a) nav.removeAttribute("ment2k-noaddress"); else nav.setAttribute("ment2k-noaddress", l ? "links" : "all"); }
  if (plain) return;
  s.buttons.forEach((k, i) => {
    let n = OWN[k] ? doc.getElementById(OWN[k]) : null;
    if (k == "-") { n = doc.createElementNS(XUL, "box"); n.className = "ment2k-bar-line"; } else if (MORE[k]) n = extra(win, k, sizes, build);
    if (!n) return;
    if (!OWN[k]) { n.setAttribute("ment2k-extra", "true"); n.setAttribute("skipintoolbarset", "true"); tb.append(n); }
    else if (NAMES[k] && n.getAttribute("label") != NAMES[k]) { n.removeAttribute("data-l10n-id"); n.setAttribute("label", NAMES[k]); }
    n.setAttribute("ment2k-pic", k); n.style.setProperty("--ment2k-order", i + 1);
  });
  for (const [k, id] of Object.entries(OWN)) if (!s.buttons.includes(k)) doc.getElementById(id)?.setAttribute("ment2k-off", "true");
}
const windows = () => [...Services.wm.getEnumerator("navigator:browser")];
export function start(win, sizes, build) {
  draw(win, sizes, build);
  if (watching) return; watching = true;
  Services.prefs.addObserver("ment2k.ie.", { observe() { for (const w of windows()) try { draw(w, sizes, build); } catch (e) { Services.console.logStringMessage("ment2k-ie5: toolbar: " + e); } } });
}
export const links = on => on === undefined ? Services.prefs.getBoolPref(LINKS, true) : Services.prefs.setBoolPref(LINKS, on);
export const address = on => on === undefined ? Services.prefs.getBoolPref(ADDRESS, true) : Services.prefs.setBoolPref(ADDRESS, on);
let open = null;
export async function customize() {
  if (open) return;
  const { Subprocess } = ChromeUtils.importESModule("resource://gre/modules/Subprocess.sys.mjs");
  try {
    open = await Subprocess.call({ command: "/usr/local/bin/ment2k-cpl2", arguments: ["ietoolbar", Services.prefs.getStringPref(PREF, "{}")], stderr: "ignore" });
    let rest = "", t;
    while ((t = await open.stdout.readString())) {
      rest += t; const lines = rest.split("\n"); rest = lines.pop();
      if (lines.length) { const s = JSON.parse(lines.pop()); if (!s.buttons) delete s.buttons; Services.prefs.setStringPref(PREF, JSON.stringify(s)); }
    }
  } catch (e) { Services.console.logStringMessage("ment2k-ie5: Customize: " + e); }
  open = null;
}
