/* File > Page Setup of Internet Explorer 5 (dialog 1546 of shdoclc.dll). What it sets are Firefox's own print settings, the "print.print_*" preferences:
 * paper, margins, orientation, header and footer. Header and footer are typed with IE's codes and kept as Firefox's:
 *   &w title  &u address  &d date  &p page  &p of &P page of total  && ampersand  &b the text after it is centred, after a second &b at the right.
 * pageSetup() of ie5.sys.mjs hands them to every print job, whatever the printer.
 * Grey: Source and Printer... are chosen in the Print box (Print asks the printer itself). */
const $ = id => document.getElementById(id), PR = Services.prefs, B = "print.", SIDES = ["left", "center", "right"], EDGES = ["left", "right", "top", "bottom"];
const str = (k, d) => PR.getStringPref(B + k, d), num = (k, d) => { const v = parseFloat(str(k, "")); return isFinite(v) ? v : d; };
// name in Windows, id, width and height in inches; the printer's own list is asked first
const PAPERS = [["Letter", "na_letter", 8.5, 11], ["Legal", "na_legal", 8.5, 14], ["Executive", "na_executive", 7.25, 10.5], ["A4", "iso_a4", 8.268, 11.693], ["A5", "iso_a5", 5.827, 8.268], ["B5 (JIS)", "jis_b5", 7.165, 10.118]];
let papers = PAPERS.map(([name, id, w, h]) => ({ name, id, w, h }));

/** IE's line -> [left, center, right] in Firefox's codes. Throws the code that Firefox has nothing for. */
function toFirefox(line) {
  const parts = [""]; let i = 0;
  while (i < line.length) {
    const rest = line.slice(i), c = rest[1]?.toLowerCase(), add = (t, n) => { parts[parts.length - 1] += t; i += n; };
    if (rest[0] != "&" || !c) { add(rest[0], 1); continue; }
    if (/^&p of &P/.test(rest)) add("&PT", 8);
    else if (rest[1] == "P") throw rest.slice(0, 2);
    else if (c == "b") { if (parts.length < 3) parts.push(""); i += 2; }
    else if ("wudp".includes(c)) add({ w: "&T", u: "&U", d: "&D", p: "&P" }[c], 2);
    else if (c == "&") add("&", 2);
    else throw rest.slice(0, 2);
  }
  return parts.length == 1 ? [parts[0], "", ""] : parts.length == 2 ? [parts[0], "", parts[1]] : parts;      // "&w&bPage &p": left and right
}
function toIE(l) {
  const t = l.map(s => s.replace(/&PT|&[TUDP]|&/g, m => ({ "&PT": "&p of &P", "&T": "&w", "&U": "&u", "&D": "&d", "&P": "&p" })[m] || "&&"));
  return t[1] ? t.join("&b") : t[2] ? t[0] + "&b" + t[2] : t[0];
}
const DEF = { header: ["&T", "", "Page &PT"], footer: ["&U", "", "&D"] };
function say(text) { const a = { text, title: "Page Setup", icon: "warning", buttons: ["OK"], def: 0, result: -1 }; window.openDialog("chrome://paneless-oe/content/msgbox.xhtml", "_blank", "chrome,titlebar,dialog=yes,modal=yes,centerscreen,resizable=no", a); }

function paper() { return papers.find(p => p.id == $("size").value) || papers[0]; }
function draw() {                                                       // the sheet at the right: its shape, the direction and the margins
  const p = paper(), wide = $("wide").checked, W = wide ? p.h : p.w, H = wide ? p.w : p.h, k = Math.min(112 / W, 112 / H), w = Math.round(W * k), h = Math.round(H * k), x = 312 - (w >> 1), y = 67 - (h >> 1);
  const put = (e, l, t, a, b) => { e.style.left = l + "px"; e.style.top = t + "px"; e.style.width = Math.max(0, a) + "px"; e.style.height = Math.max(0, b) + "px"; };
  put($("shade"), x + 4, y + 4, w, h); put($("paper"), x, y, w, h);
  const m = e => Math.round((parseFloat($(e).value) || 0) * k); put($("text"), m("left"), m("top"), w - 2 - m("left") - m("right") - 2, h - 2 - m("top") - m("bottom") - 2);
}
async function printerPapers() {
  try {
    const list = Cc["@mozilla.org/gfx/printerlist;1"].getService(Ci.nsIPrinterList), name = str("print_printer", "") || list.systemDefaultPrinterName, pr = name && await list.getPrinterByName(name);
    const info = pr && await pr.printerInfo, own = info ? [...info.paperList].map(p => ({ name: { "US Letter": "Letter", "US Legal": "Legal" }[p.name] || p.name, id: p.id, w: p.width / 72, h: p.height / 72 })).filter(p => p.id && p.w > 0) : [];
    if (own.length) papers = own;
  } catch (e) { /* no printer: the usual papers */ }
}
function save() {
  let lines;
  try { lines = { header: toFirefox($("head").value), footer: toFirefox($("foot").value) }; } catch (e) { if (typeof e != "string") throw e; say(`'${e}' cannot be used here. Use &w, &u, &d, &p, &p of &P, && and &b.`); return false; }
  const p = paper(), wide = $("wide").checked, m = {}, W = wide ? p.h : p.w, H = wide ? p.w : p.h;
  for (const e of EDGES) { const v = $(e).value.trim().replace(",", "."); if (!/^\d*\.?\d+$/.test(v)) { say("The margin you entered is not a number."); $(e).focus(); $(e).select(); return false; } m[e] = +v; }
  if (m.left + m.right >= W || m.top + m.bottom >= H) { say("The margins you entered do not fit on the paper."); $("left").focus(); return false; }
  const out = { print_paper_id: p.id, print_paper_width: String(p.w), print_paper_height: String(p.h) };
  for (const e of EDGES) out["print_margin_" + e] = String(m[e]);
  for (const k in lines) SIDES.forEach((s, i) => { out["print_" + k + s] = lines[k][i]; });
  for (const k in out) PR.setStringPref(B + k, out[k]);
  PR.setIntPref(B + "print_paper_size_unit", 0); PR.setIntPref(B + "print_orientation", wide ? 1 : 0);
  return true;
}
window.addEventListener("load", async () => {
  await printerPapers();
  let cur = papers.find(p => p.id == str("print_paper_id", ""));
  if (!cur) { const metric = !/^(en(-US|-CA)?|es-MX)\b(?!-(GB|AU|IE|NZ))/.test(Services.locale.regionalPrefsLocales[0] || "en-US"); cur = papers.find(p => p.name == (metric ? "A4" : "Letter")) || papers[0]; }
  for (const p of papers) { const o = document.createElement("option"); o.value = p.id; o.textContent = p.name; o.selected = p == cur; $("size").append(o); }
  $("head").value = toIE(SIDES.map((s, i) => str("print_header" + s, DEF.header[i]))); $("foot").value = toIE(SIDES.map((s, i) => str("print_footer" + s, DEF.footer[i])));
  for (const e of EDGES) $(e).value = String(Math.round(num("print_margin_" + e, 0.75) * 1000) / 1000);
  $(PR.getIntPref(B + "print_orientation", 0) == 1 ? "wide" : "tall").checked = true;
  draw(); document.addEventListener("input", draw); document.addEventListener("change", draw);
  $("go").addEventListener("click", () => { if (save()) window.close(); }); $("no").addEventListener("click", () => window.close());
  window.addEventListener("keydown", e => { if (e.key == "Escape") window.close(); else if (e.key == "Enter" && document.activeElement.localName != "button") { e.preventDefault(); if (save()) window.close(); } });
  $("size").focus();
});
