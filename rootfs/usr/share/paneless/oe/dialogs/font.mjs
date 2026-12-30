// The Windows 2000 "Font" dialog, and Outlook Express's "Fonts" dialog (fonts and encoding for reading messages).
import { Page, X, Y, el, px, size, title, msg, dialog, ui, cap, close, setText, prefs, arg, focusFirst } from "chrome://paneless-oe/content/dialogs/engine.mjs";
export const COLORS = [["#000000", "Black"], ["#800000", "Maroon"], ["#008000", "Green"], ["#808000", "Olive"], ["#000080", "Navy"], ["#800080", "Purple"], ["#008080", "Teal"], ["#808080", "Gray"],
  ["#C0C0C0", "Silver"], ["#FF0000", "Red"], ["#00FF00", "Lime"], ["#FFFF00", "Yellow"], ["#0000FF", "Blue"], ["#FF00FF", "Fuchsia"], ["#00FFFF", "Aqua"], ["#FFFFFF", "White"]];
export const HTML_PT = { 1: 8, 2: 10, 3: 12, 4: 14, 5: 18, 6: 24, 7: 36 };
export function families(lang = null, generic = null) {
  let l = []; try { l = Cc["@mozilla.org/gfx/fontenumerator;1"].createInstance(Ci.nsIFontEnumerator).EnumerateFonts(lang, generic); } catch (e) {}
  return [...new Set(l)].filter(f => !/^(PANELESS|\.|Noto Color|Noto Sans [A-Z]|Noto Serif [A-Z])/.test(f)).sort((a, b) => a.localeCompare(b));
}
/** edit field with its list always open (CBS_SIMPLE) */
function simple(p, id, list, value, onpick, draw) {
  const c = p.c[id]; c.el.textContent = ""; c.el.hidden = true; const h = Y(76), box = px(el("div", "sc", p.el), c.x, c.y, c.w, h);
  const e = el("input", "ed", box, { type: "text" }); px(e, 0, 0, c.w, 20); const lb = el("div", "lb", box, { tabIndex: -1 }); px(lb, 0, 22, c.w, h - 22);
  const o = { el: e, value, set(v, pick) { o.value = v; e.value = v; for (const r of lb.children) { const s = r.textContent == v; r.classList.toggle("sel", s); if (s) r.scrollIntoView({ block: "nearest" }); } if (pick) onpick(v); } };
  for (const v of list) { const r = el("div", "lbi", lb); r.textContent = v; draw?.(r, v); r.addEventListener("mousedown", () => { o.set(v, true); e.focus(); e.select(); }); }
  e.addEventListener("input", () => { const m = list.find(x => x.toLowerCase().startsWith(e.value.toLowerCase())); if (e.value && m) { o.value = m; for (const r of lb.children) { r.classList.toggle("sel", r.textContent == m); if (r.textContent == m) r.scrollIntoView({ block: "nearest" }); } onpick(m); } });
  e.addEventListener("blur", () => o.set(o.value));
  e.addEventListener("keydown", ev => { const i = list.indexOf(o.value), n = { ArrowDown: i + 1, ArrowUp: i - 1, PageDown: Math.min(list.length - 1, i + 6), PageUp: Math.max(0, i - 6) }[ev.key]; if (n !== undefined) { ev.preventDefault(); if (list[n]) { o.set(list[n], true); e.select(); } } });
  o.set(value); return o;
}
/** arg: {face, pt, color, bold, italic, styles: bool, effects: bool, sizes: [..]}; result the same shape */
export function main() {
  const a = arg, st = { face: a.face || "Arial", pt: a.pt || 10, color: (a.color || "#000000").toUpperCase(), style: (a.bold ? "Bold" : "") + (a.bold && a.italic ? " " : "") + (a.italic ? "Italic" : "") || "Regular", under: !!a.under, strike: !!a.strike };
  cap.help = true;
  const p = dialog("c1543", { hide: [1026, 1038], ok: () => { a.result = { face: st.face, pt: +st.pt, color: st.color, bold: /Bold/.test(st.style), italic: /Italic/.test(st.style), under: st.under, strike: st.strike }; } });
  const sample = p.c[1092].el; sample.hidden = false; sample.classList.add("smp");
  const upd = () => { sample.style.cssText += `;font:${/Italic/.test(st.style) ? "italic " : ""}${/Bold/.test(st.style) ? "bold " : ""}${Math.round(st.pt * 96 / 72)}px "${st.face}" !important;color:${st.color} !important;text-decoration:${[st.under && "underline", st.strike && "line-through"].filter(Boolean).join(" ") || "none"} !important`; };
  const f = families(); if (!f.includes(st.face)) f.unshift(st.face);
  const face = simple(p, 1136, f, st.face, v => { st.face = v; upd(); });
  simple(p, 1137, a.styles === false ? ["Regular"] : ["Regular", "Italic", "Bold", "Bold Italic"], a.styles === false ? "Regular" : st.style, v => { st.style = v; upd(); });
  simple(p, 1138, (a.sizes || [8, 9, 10, 11, 12, 14, 16, 18, 20, 22, 24, 26, 28, 36, 48, 72]).map(String), String(st.pt), v => { st.pt = +v; upd(); });
  p.set(1040, st.strike).set(1041, st.under).on(1040, () => { st.strike = p.get(1040); upd(); }).on(1041, () => { st.under = p.get(1041); upd(); });
  if (a.effects === false) p.enable([1040, 1041], false);
  const cl = COLORS.some(c => c[0] == st.color) ? COLORS : [[st.color, "Custom"], ...COLORS]; p.c[1139].combo.list = cl; swatches(p.c[1139].combo); p.set(1139, st.color).on(1139, v => { st.color = v; upd(); });
  p.c[1140].combo.list = ["Western"]; upd(); focusFirst(face.el);
}
export function swatches(combo) { [...combo.pop.children].forEach(m => { if (/^#/.test(m.getAttribute("value"))) { m.classList.add("sw"); m.style.setProperty("--sw", m.getAttribute("value")); } }); combo.el.classList.add("sw"); const u = () => { const v = combo.value; combo.el.classList.toggle("sw", /^#/.test(v)); combo.el.style.setProperty("--sw", v || "transparent"); }; combo.el.addEventListener("change", u); const s = Object.getOwnPropertyDescriptor(Object.getPrototypeOf(combo), "value"); Object.defineProperty(combo, "value", { get() { return s.get.call(this); }, set(v) { s.set.call(this, v); u(); } }); u(); }

const GROUPS = [["x-western", "Western European"], ["x-unicode", "Unicode"], ["x-central-euro", "Central European", 1], ["x-cyrillic", "Cyrillic"], ["el", "Greek"], ["ar", "Arabic"], ["he", "Hebrew"], ["ja", "Japanese"], ["ko", "Korean"], ["th", "Thai"], ["zh-CN", "Chinese Simplified"], ["zh-TW", "Chinese Traditional"], ["x-devanagari", "Devanagari"], ["x-tamil", "Tamil"], ["x-armn", "Armenian"], ["x-geor", "Georgian"], ["x-math", "Math", 1]].filter(g => !g[2]);
const SIZES = [["12", "Smallest"], ["14", "Smaller"], ["16", "Medium"], ["18", "Larger"], ["20", "Largest"]];
export function reading() {
  cap.help = true; const ch = {}; let g = "x-western";
  const S = (k, d = "") => { try { return prefs.getStringPref(k); } catch (e) { return d; } }, I = (k, d) => { try { return prefs.getIntPref(k); } catch (e) { return d; } };
  const get = q => ch[q] ||= { prop: S(`font.name.${S("font.default." + q, "serif")}.${q}`), fix: S("font.name.monospace." + q), size: I("font.size.variable." + q, 16) };
  const p = dialog("i1620", { ok: () => {
    for (const [q, c] of Object.entries(ch)) if (c.changed) { for (const k of ["serif", "sans-serif"]) prefs.setStringPref(`font.name.${k}.${q}`, c.prop); prefs.setStringPref("font.name.monospace." + q, c.fix); prefs.setIntPref("font.size.variable." + q, c.size); prefs.setIntPref("font.size.monospace." + q, Math.max(10, c.size - 3)); }
    arg.result = true;
  } });
  p.c[1618].combo.list = ["Unicode (UTF-8)"]; p.enable([1618, 1619], false); p.text(1615, "Unicode (UTF-8)", true);         // every message states its own encoding; new ones are UTF-8
  const all = families(), mono = families(null, "monospace"); const L = p.c[1616].list; L.items = GROUPS.map(x => ({ cells: [x[1]], data: x[0] }));
  // no choice made yet: the list shows the font that is really used, as Outlook Express does
  const names = (q, gen, l, cur) => { if (cur && !l.includes(cur)) l = [cur, ...l]; let d = ""; try { d = Cc["@mozilla.org/gfx/fontenumerator;1"].createInstance(Ci.nsIFontEnumerator).getDefaultFont(q, gen) || ""; } catch (e) {} return [["", d || "Default"], ...l.filter(f => f != d).map(f => [f, f])]; };
  const show = () => { const c = get(g); p.c[1613].combo.list = names(g, S("font.default." + g, "serif"), all, c.prop); p.set(1613, c.prop); p.c[1614].combo.list = names(g, "monospace", mono.length ? mono : all, c.fix); p.set(1614, c.fix); p.c[1617].combo.list = SIZES.some(s => +s[0] == c.size) ? SIZES : [...SIZES, [String(c.size), c.size + " pixels"]]; p.set(1617, String(c.size)); };
  L.onselect = r => { if (r) { g = r.data; show(); } }; L.select(L.items[0]);
  p.on(1613, v => { const c = get(g); c.prop = v; c.changed = 1; }).on(1614, v => { const c = get(g); c.fix = v; c.changed = 1; }).on(1617, v => { const c = get(g); c.size = +v; c.changed = 1; });
}
