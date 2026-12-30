// PANELESS dialog engine: rebuilds Outlook Express 5 dialogs from layouts.mjs (dialog units) with the shared Win2K controls.
//   dialog(key, opts)  one-template dialog        Sheet  property sheet (tabs, OK/Cancel/Apply)
//   Wizard             Internet Connection Wizard   ListView, TreeView, Combo   common controls
import { LAYOUT } from "chrome://paneless-oe/content/dialogs/layouts.mjs";
export const { OE } = ChromeUtils.importESModule("chrome://paneless-oe/content/oe.sys.mjs");
export const { MailServices } = ChromeUtils.importESModule("resource:///modules/MailServices.sys.mjs");
export { LAYOUT };
export const ART = "chrome://paneless-oe/content/dialogs/art/";
export const X = v => Math.floor(v * 1.5 + 0.5), Y = v => Math.floor(v * 1.625 + 0.5);   // MapDialogRect, 6x13 base units
const doc = document, root = doc.documentElement, XUL = "http://www.mozilla.org/keymaster/gatekeeper/there.is.only.xul";
export const arg = window.arguments?.[0]?.wrappedJSObject || window.arguments?.[0] || {};
export const prefs = Services.prefs;

export function el(tag, cls, parent, props) {
  const e = doc.createElement(tag);
  if (cls) e.className = cls;
  if (props) for (const k in props) k == "style" ? (e.style.cssText = props[k]) : k in e ? (e[k] = props[k]) : e.setAttribute(k, props[k]);
  parent?.append(e);
  return e;
}
export const xul = (tag, parent, attrs) => {
  const e = doc.createElementNS(XUL, tag);
  for (const k in attrs || {}) e.setAttribute(k, attrs[k]);
  parent?.append(e);
  return e;
};
const px = (e, x, y, w, h) => { const s = e.style; s.left = x + "px"; s.top = y + "px"; if (w != null) s.width = w + "px"; if (h != null) s.height = h + "px"; return e; };
export { px };
/** "&Name" -> N underlined; returns the access key. "&&" is a plain ampersand. */
export function setText(e, text, plain) {
  e.textContent = ""; let key = "";
  if (plain) { e.textContent = text; return ""; }
  const m = /^((?:[^&]|&&)*)&([^&])([^]*)$/.exec(text), un = s => s.replace(/&&/g, "&");
  if (m) { e.append(un(m[1])); el("u", "", e).textContent = m[2]; e.append(un(m[3])); key = m[2].toLowerCase(); }
  else e.textContent = un(text);
  if (key) e.dataset.key = key; else delete e.dataset.key;
  return key;
}
export const icon = (e, name) => { if (name?.includes(":")) { e.style.cssText += ";" + name; return e; } e.style.backgroundImage = name ? `url("${ART}${name}.png")` : ""; return e; };
/** one cell of an icon strip as inline style: strip("fld16", 6, 16) */
export const strip = (name, i, size = 16) => `background-image:url("${ART}${name}.png");background-position:${-i * size}px 0`;

// Windows 2000 had no "show password" eye; only a user-agent sheet can reach that part of the field
try { window.windowUtils.loadSheetUsingURIString("data:text/css,input::-moz-reveal{display:none !important}", Ci.nsIDOMWindowUtils.AGENT_SHEET); } catch (e) { OE.log("reveal: " + e); }

/* ---------------------------------------------------------------- Windows 2000 scroll bars (Gecko's own cannot be styled) */
export function scrollbars(frame, view = frame) {
  const S = 16, bars = {}, clampN = (v, a, b) => Math.max(a, Math.min(b, v)); view.style.scrollbarWidth = "none"; let queued = false;
  const mk = ax => {
    const v = ax == "v", b = el("div", "sb " + ax, frame.parentNode), a1 = el("span", "sba " + (v ? "up" : "lf"), b), th = el("span", "sbt", b), a2 = el("span", "sba " + (v ? "dn" : "rt"), b); b.hidden = true;
    const pos = () => v ? view.scrollTop : view.scrollLeft, go = p => { v ? view.scrollTop = p : view.scrollLeft = p; }, len = () => v ? view.clientHeight : view.clientWidth, all = () => v ? view.scrollHeight : view.scrollWidth;
    const hold = (ev, f) => { ev.preventDefault(); ev.stopPropagation(); if (ev.button) return; f(); let n = 0; const t = setInterval(() => { if (++n > 5) f(); }, 50); addEventListener("mouseup", () => clearInterval(t), { once: true, capture: true }); };
    a1.addEventListener("mousedown", ev => hold(ev, () => go(pos() - 16))); a2.addEventListener("mousedown", ev => hold(ev, () => go(pos() + 16)));
    b.addEventListener("mousedown", ev => { if (ev.target != b) return; hold(ev, () => { const q = th.getBoundingClientRect(), m = v ? ev.clientY : ev.clientX, x = v ? q.top : q.left, y = v ? q.bottom : q.right; if (m < x) go(pos() - len()); else if (m > y) go(pos() + len()); }); });
    th.addEventListener("mousedown", ev => { ev.preventDefault(); ev.stopPropagation(); const s0 = v ? ev.screenY : ev.screenX, p0 = pos(), k = (all() - len()) / Math.max(1, b.room - b.th), mv = e2 => go(p0 + ((v ? e2.screenY : e2.screenX) - s0) * k), up = () => { removeEventListener("mousemove", mv, true); removeEventListener("mouseup", up, true); }; addEventListener("mousemove", mv, true); addEventListener("mouseup", up, true); });
    return bars[ax] = { b, th, pos, len, all };
  };
  mk("v"); mk("h");
  const draw = () => {
    queued = false; if (!frame.offsetParent) { bars.v.b.hidden = bars.h.b.hidden = true; return; }
    const pad = on => { frame.classList.toggle("sbv", on); }; pad(false); const V = getComputedStyle(view).overflowY != "hidden" && view.scrollHeight > view.clientHeight + 1; pad(V); const H = !["hidden", "clip"].includes(getComputedStyle(view).overflowX) && view.scrollWidth > view.clientWidth + 1; frame.classList.toggle("sbh", H);
    const x = frame.offsetLeft + 2, y = frame.offsetTop + 2, w = frame.offsetWidth - 4, h = frame.offsetHeight - 4; bars.v.b.hidden = !V; bars.h.b.hidden = !H;
    if (V) px(bars.v.b, x + w - S, y, S, h - (H ? S : 0)); if (H) px(bars.h.b, x, y + h - S, w - (V ? S : 0), S); move();
  };
  const move = () => { for (const [ax, o] of Object.entries(bars)) { if (o.b.hidden) continue; const L = parseInt(ax == "v" ? o.b.style.height : o.b.style.width), room = L - 2 * S, t = clampN(Math.round(room * o.len() / o.all()), 8, room), p = S + Math.round((room - t) * o.pos() / Math.max(1, o.all() - o.len())); o.b.room = room; o.b.th = t; o.th.hidden = room < 8; ax == "v" ? (o.th.style.top = p + "px", o.th.style.height = t + "px") : (o.th.style.left = p + "px", o.th.style.width = t + "px"); } };
  const q = () => { if (!queued) { queued = true; requestAnimationFrame(draw); } };
  view.addEventListener("scroll", move); view.addEventListener("input", q); new ResizeObserver(q).observe(frame); new MutationObserver(q).observe(view, { childList: true, subtree: true, characterData: true }); q();
}

/* ---------------------------------------------------------------- combo box: XUL menulist (drop-down list) or edit + arrow */
export class Combo {
  constructor(parent, editable, name) {
    this.items = []; this.editable = editable; this.on = null;
    if (editable) {
      this.el = el("div", "cbx", parent);
      this.input = el("input", "", this.el, { type: "text" });
      const b = el("span", "cbb", this.el);
      this.pop = xul("menupopup", this.el, { class: "cbp" });
      b.addEventListener("mousedown", e => { e.preventDefault(); if (this.input.disabled) return; this.input.focus(); this.pop.style.minWidth = this.el.offsetWidth + "px"; this.pop.openPopup(this.el, "after_start", 0, 0); });
      this.input.addEventListener("keydown", e => { if (e.key == "ArrowDown" || e.key == "F4") b.dispatchEvent(new MouseEvent("mousedown", { cancelable: true })); });
      this.input.addEventListener("input", () => this.on?.(this.value));
    } else {
      this.el = xul("menulist", parent, { class: "cb", native: "false" });
      this.pop = xul("menupopup", this.el, { class: "cbp" });
      this.el.addEventListener("command", () => { this.fire(); });
      this.input = this.el;
    }
  }
  fire() {
    if (!this.editable) { const i = [...this.pop.children].indexOf(this.el.selectedItem); if (i >= 0) { this.cur = this.items[i][0]; this.el.setAttribute("label", this.items[i][1]); } }
    this.on?.(this.value); this.el.dispatchEvent(new Event("change", { bubbles: true }));
  }
  /** items: [[value, label], ...] or [label, ...] */
  set list(items) {
    this.items = items.map(i => Array.isArray(i) ? i : [i, i]); this.pop.textContent = "";
    for (const [v, l] of this.items) {
      const m = xul("menuitem", this.pop, { label: l, value: v });
      if (this.editable) m.addEventListener("command", () => { this.input.value = l; this.fire(); });
    }
    if (!this.editable && this.items.length) this.value = this.items[0][0];
  }
  get value() {
    if (this.editable) { const f = this.items.find(i => i[1] == this.input.value); return f ? f[0] : this.input.value; }
    return this.cur;
  }
  set value(v) {
    const f = this.items.find(i => i[0] === v || String(i[0]) === String(v));
    if (this.editable) { this.input.value = f ? f[1] : v; return; }
    this.cur = f ? f[0] : undefined;
    this.el.setAttribute("label", f ? f[1] : ""); this.el.setAttribute("value", f ? f[0] : "");
    const i = this.items.indexOf(f), m = this.pop.children[i];
    try { if (m) this.el.selectedItem = m; } catch (e) {}
  }
  get label() { return this.editable ? this.input.value : (this.items.find(i => i[0] === this.cur) || [0, ""])[1]; }
}
/* ---------------------------------------------------------------- list view (report view with header, check boxes, 16 px icons) */
export class ListView {
  /** o: cols [{t, w, a}], header, checks, icons, multi, full (full-row select), sort, big (32 px icon view) */
  constructor(parent, o = {}) {
    this.o = o; this.rows = []; this.sel = new Set(); this.focusRow = -1; this.sortCol = -1; this.sortDir = 1;
    this.el = el("div", "lv" + (o.full ? " full" : "") + (o.cls ? " " + o.cls : ""), parent, { tabIndex: 0 });
    if (o.header !== false && o.cols) {
      this.head = el("div", "lvh", this.el);
      o.cols.forEach((c, i) => {
        const h = el("div", "lvhc", this.head); h.style.width = c.w + "px"; el("span", "", h).textContent = c.t;
        if (o.sort !== false) h.addEventListener("click", ev => { if (!ev.target.classList.contains("grip")) this.sort(i, this.sortCol == i ? -this.sortDir : 1); });
        const g = el("div", "grip", h);
        g.addEventListener("mousedown", ev => {
          ev.preventDefault(); const x = ev.screenX, w = c.w;
          const mv = e2 => { c.w = Math.max(10, w + e2.screenX - x); this.widths(); };
          const up = () => { removeEventListener("mousemove", mv, true); removeEventListener("mouseup", up, true); };
          addEventListener("mousemove", mv, true); addEventListener("mouseup", up, true);
        });
      });
      el("div", "lvhc rest", this.head);
    }
    this.body = el("div", "lvb", this.el);
    scrollbars(this.el, this.body);
    this.el.addEventListener("mousedown", ev => this.down(ev));
    this.el.addEventListener("dblclick", ev => { if (ev.target.closest(".lvr") && !ev.target.closest(".lvc")) this.ondbl?.(this.current); });
    this.el.addEventListener("keydown", ev => this.key(ev));
    this.body.addEventListener("scroll", () => { if (this.head) this.head.scrollLeft = this.body.scrollLeft; });
  }
  widths() {
    this.o.cols.forEach((c, i) => { if (this.head) this.head.children[i].style.width = c.w + "px"; });
    for (const r of this.body.children) this.o.cols.forEach((c, i) => { if (r.cells[i]) r.cells[i].style.width = c.w + "px"; });
  }
  /** rows: [{cells: [text...], icon: css style of the icon, check: bool, data}] */
  set items(rows) { this.rows = rows; this.sel.clear(); this.focusRow = -1; this.draw(); }
  get items() { return this.rows; }
  draw() {
    this.body.textContent = "";
    const cols = this.o.cols || [{ w: 0 }];
    this.rows.forEach((r, n) => {
      const d = el("div", "lvr" + (this.sel.has(r) ? " sel" : "") + (r.gray ? " gray" : ""), this.body); d.cells = []; d.row = r; r.el = d;
      cols.forEach((c, i) => {
        const t = el("div", "lvt", d); d.cells.push(t);
        if (c.w) t.style.width = c.w + "px";
        if (c.a) t.style.textAlign = c.a;
        if (i == 0) {
          if (this.o.checks) { const k = el("span", "lvc" + (r.check ? " on" : ""), t); k.dataset.n = n; }
          if (this.o.icons !== false) { const ic = el("span", "lvi", t); if (r.icon) ic.style.cssText = r.icon; }
        } else if (r.icons?.[i]) el("span", "lvi", t).style.cssText = r.icons[i];
        const s = el("span", "lvl", t); s.textContent = r.cells[i] ?? ""; if (r.bold) s.classList.add("bold");
      });
    });
    this.head?.querySelectorAll(".sorted").forEach(e => e.classList.remove("sorted", "desc"));
    if (this.head && this.sortCol >= 0) this.head.children[this.sortCol].classList.add("sorted", ...(this.sortDir < 0 ? ["desc"] : []));
  }
  sort(i, dir = 1) {
    this.sortCol = i; this.sortDir = dir; const k = r => r.sort?.[i] ?? r.cells[i] ?? "";
    this.rows.sort((a, b) => (a.rank || 0) - (b.rank || 0) || dir * (typeof k(a) == "number" ? k(a) - k(b) : String(k(a)).localeCompare(String(k(b)))));
    this.draw();
  }
  down(ev) {
    const c = ev.target.closest(".lvc"), r = ev.target.closest(".lvr");
    if (ev.target.closest(".lvh")) return;
    if (c) { this.toggle(this.rows[+c.dataset.n]); this.select(this.rows[+c.dataset.n]); return; }
    if (!r) { if (!this.o.keep && !this.o.multi) return; this.select(null); return; }
    if (this.o.multi && ev.ctrlKey) { this.sel.has(r.row) ? this.sel.delete(r.row) : this.sel.add(r.row); this.focusRow = this.rows.indexOf(r.row); this.mark(); }
    else if (this.o.multi && ev.shiftKey && this.focusRow >= 0) { const a = this.focusRow, b = this.rows.indexOf(r.row); this.sel = new Set(this.rows.slice(Math.min(a, b), Math.max(a, b) + 1)); this.mark(); }
    else if (!(ev.button == 2 && this.sel.has(r.row))) this.select(r.row);
  }
  toggle(r) { r.check = !r.check; r.el.querySelector(".lvc").classList.toggle("on", r.check); this.oncheck?.(r); this.el.dispatchEvent(new Event("change", { bubbles: true })); }
  mark() { for (const d of this.body.children) { d.classList.toggle("sel", this.sel.has(d.row)); d.classList.toggle("foc", this.rows[this.focusRow] == d.row); } this.onselect?.(this.current); }
  select(r) { this.sel.clear(); if (r) this.sel.add(r); this.focusRow = r ? this.rows.indexOf(r) : -1; this.mark(); r?.el?.scrollIntoView({ block: "nearest", inline: "nearest" }); }
  /** rename in place: done(text) on Enter or when the focus leaves, nothing on Esc */
  edit(r, i, done) {
    if (!r) return; const t = r.el.cells[i], l = t.querySelector(".lvl"), e = el("input", "lve", t, { type: "text" }); e.value = l.textContent; l.hidden = true; e.style.width = Math.max(40, l.textContent.length * 7 + 14) + "px";
    let over = false; const end = ok => { if (over) return; over = true; const v = e.value; e.remove(); l.hidden = false; this.el.focus(); if (ok) done(v); };
    e.addEventListener("keydown", ev => { ev.stopPropagation(); if (ev.key == "Enter") { ev.preventDefault(); end(true); } else if (ev.key == "Escape") { ev.preventDefault(); end(false); } }); e.addEventListener("blur", () => end(true)); e.addEventListener("mousedown", ev => ev.stopPropagation()); e.addEventListener("input", ev => ev.stopPropagation());
    setTimeout(() => { e.focus(); e.select(); }, 0);
  }
  get current() { return [...this.sel][0] || null; }
  get selected() { return this.rows.filter(r => this.sel.has(r)); }
  key(ev) {
    const n = this.rows.length; if (!n) return;
    let i = this.focusRow; const pg = Math.max(1, Math.floor(this.body.clientHeight / 17) - 1);
    if (ev.key == " " && this.o.checks && this.current) { ev.preventDefault(); this.toggle(this.current); return; }
    if (ev.key == "Enter") { if (this.ondbl && this.current && this.o.enter) { ev.preventDefault(); ev.stopPropagation(); this.ondbl(this.current); } return; }
    if (ev.ctrlKey && ev.key == "a" && this.o.multi) { this.sel = new Set(this.rows); this.mark(); ev.preventDefault(); return; }
    const mv = { ArrowDown: i + 1, ArrowUp: i - 1, Home: 0, End: n - 1, PageDown: i + pg, PageUp: i - pg }[ev.key];
    if (mv === undefined) {
      if (ev.key.length == 1 && !ev.altKey && !ev.ctrlKey && ev.key != " ") {
        for (let k = 1; k <= n; k++) { const r = this.rows[(i + k + n) % n]; if (String(r.cells[0]).toLowerCase().startsWith(ev.key.toLowerCase())) { this.select(r); ev.stopPropagation(); break; } }
      }
      return;
    }
    ev.preventDefault(); const t = Math.min(n - 1, Math.max(0, mv));
    if (ev.shiftKey && this.o.multi) { this.anchor ??= i; const a = this.anchor; this.focusRow = t; this.sel = new Set(this.rows.slice(Math.min(a, t), Math.max(a, t) + 1)); this.mark(); return; }
    this.anchor = null; this.select(this.rows[t]);
  }
}

/* ---------------------------------------------------------------- tree view with dotted lines and +/- boxes */
export class TreeView {
  /** nodes: [{label, icon (css), open, children, data, check, gray}] */
  constructor(parent, o = {}) {
    this.o = o; this.nodes = []; this.cur = null;
    this.el = el("div", "tv", parent, { tabIndex: 0 }); scrollbars(this.el);
    this.el.addEventListener("mousedown", ev => {
      const r = ev.target.closest(".tvr"); if (!r) return;
      if (ev.target.closest(".tvb")) return this.expand(r.node, !r.node.open);
      if (ev.target.closest(".tvk")) { r.node.check = !r.node.check; this.oncheck?.(r.node); this.draw(); return; }
      if (ev.target.closest(".tvl, .tvi")) this.select(r.node);
    });
    this.el.addEventListener("dblclick", ev => { const r = ev.target.closest(".tvr"); if (r && ev.target.closest(".tvl, .tvi")) { if (this.ondbl) this.ondbl(r.node); else if (r.node.children?.length) this.expand(r.node, !r.node.open); } });
    this.el.addEventListener("keydown", ev => this.key(ev));
  }
  set items(n) { this.nodes = n; const up = (l, p) => l.forEach(c => { c.parent = p; up(c.children || [], c); }); up(n, null); this.draw(); }
  flat() { const o = [], f = (l, d) => l.forEach(n => { o.push([n, d]); if (n.open && n.children?.length) f(n.children, d + 1); }); f(this.nodes, 0); return o; }
  draw() {
    this.el.textContent = "";
    for (const [n, d] of this.flat()) {
      const r = el("div", "tvr" + (n == this.cur ? " sel" : ""), this.el); r.node = n; n.el = r;
      const sib = n.parent ? n.parent.children : this.nodes, last = sib.at(-1) == n, first = !n.parent && sib[0] == n;
      const anc = []; for (let p = n.parent; p; p = p.parent) anc.unshift((p.parent ? p.parent.children : this.nodes).at(-1) == p);
      if (this.o.roots === false) anc.shift();                       // no TVS_LINESATROOT: the first level has neither lines nor a box
      anc.forEach(l => el("span", "tvx" + (l ? "" : " v"), r));
      const j = this.o.roots === false && !d ? null : el("span", "tvx j" + (last ? " last" : "") + (first ? " first" : ""), r);
      if (j && n.children?.length) el("span", "tvb" + (n.open ? " open" : ""), j);
      if (n.check !== undefined) el("span", "tvk lvc" + (n.check ? " on" : ""), r);
      const i = el("span", "tvi", r); if (n.icon) i.style.cssText = n.open && n.iconOpen || n.icon;
      const t = el("span", "tvl", r); t.textContent = n.label; if (n.bold) t.style.fontWeight = "bold";
    }
  }
  expand(n, o) { n.open = o; if (!o) for (let p = this.cur; p; p = p.parent) if (p.parent == n || p == n) { if (this.cur != n) this.select(n); break; } this.draw(); }
  select(n) { this.cur = n; for (let p = n?.parent; p; p = p.parent) p.open = true; this.draw(); n?.el.scrollIntoView({ block: "nearest", inline: "nearest" }); this.onselect?.(n); }
  key(ev) {
    const f = this.flat().map(x => x[0]), i = f.indexOf(this.cur), n = this.cur; let t;
    if (ev.key == "ArrowDown") t = f[Math.min(f.length - 1, i + 1)]; else if (ev.key == "ArrowUp") t = f[Math.max(0, i - 1)];
    else if (ev.key == "Home") t = f[0]; else if (ev.key == "End") t = f.at(-1);
    else if ((ev.key == "ArrowRight" || ev.key == "+") && n) { if (n.children?.length && !n.open) this.expand(n, true); else t = n.children?.[0]; }
    else if ((ev.key == "ArrowLeft" || ev.key == "-") && n) { if (n.open && n.children?.length) this.expand(n, false); else t = n.parent; }
    else if (ev.key == " " && n?.check !== undefined) { n.check = !n.check; this.oncheck?.(n); this.draw(); }
    else return;
    ev.preventDefault(); if (t) this.select(t);
  }
}

/* ---------------------------------------------------------------- one dialog template placed in a parent element */
export class Page {
  /** o: text {id: text}, art {id: art name}, hide [ids], lists {id: ListView options}, trees [ids], dx, dy */
  constructor(parent, key, o = {}) {
    const t = LAYOUT[key]; if (!t) throw new Error("no layout " + key);
    this.key = key; this.title = t[0]; this.w = X(t[1]); this.h = Y(t[2]); this.c = {}; this.anon = [];
    this.el = el("div", "pg", parent); this.el.style.width = this.w + "px"; this.el.style.height = this.h + "px";
    this.el.page = this; Page.n = (Page.n || 0) + 1; let grp = 0, last = null;
    for (const [id, cls, text0, x, y, w, h, st] of t[3]) {
      const text = o.text?.[id] ?? text0, px0 = X(x) + (o.dx || 0), py = Y(y) + (o.dy || 0), pw = X(w), ph = Y(h), ty = st & 0xf;
      if (st & 0x20000) grp++;
      let c = null;
      if (cls == "S") {
        const s = st & 0x1f;
        if (s == 3 || s == 14) { c = { el: el("div", "ic", this.el) }; px(c.el, px0, py, 32, 32); icon(c.el, o.art?.[id]); }
        else if (s == 0x10) { c = { el: el("div", "ln", this.el) }; px(c.el, px0, py, pw, 2); }
        else if (s == 0x11) { c = { el: el("div", "vl", this.el) }; px(c.el, px0, py, 2, ph); }
        else if (s == 7 && st & 0x1000 && h <= 1) { c = { el: el("div", "ln", this.el) }; px(c.el, px0, py, pw, 2); }   // sunken one-unit frame: an etched line
        else if (s == 4 || s == 7 || s == 0x12) { c = { el: el("div", s == 0x12 ? "ef" : "fr", this.el) }; px(c.el, px0, py, pw, ph); }
        else {
          c = { el: el("div", "st" + (h <= 10 ? " one" : "") + (st & 0x200 ? " mid" : "") + (st & 0x1000 ? " sunk" : "") + (st & 0x800000 ? " box" : ""), this.el) };
          px(c.el, px0, py, pw, ph); if (s == 12) c.el.style.overflow = "hidden"; if (s == 1) c.el.style.textAlign = "center"; if (s == 2) c.el.style.textAlign = "right";
          c.key = setText(c.el, text, st & 0x80);
        }
      } else if (cls == "B") {
        if (ty == 7) { c = { el: el("div", "gb", this.el) }; px(c.el, px0, py, pw, ph); c.key = setText(el("span", "", c.el), text); c.label = c.el.firstChild; }
        else if ([2, 3, 4, 5, 6, 9].includes(ty)) {
          const rad = ty == 4 || ty == 9, l = el("label", "ck" + (st & 0x2000 ? " ml" : ""), this.el); px(l, px0, py, pw, ph);
          const i = el("input", "", l, { type: rad ? "radio" : "checkbox" }); if (rad) i.name = "g" + Page.n + "_" + grp;
          const s = el("span", "", l); c = { el: l, input: i, label: s, key: setText(s, text) };
        } else { const b = el("button", ty == 1 || id == 1 ? "default" : "", this.el, { type: "button" }); px(b, px0, py, pw, ph); c = { el: b, input: b, label: el("span", "", b), button: true }; c.key = setText(c.label, text); }
      } else if (cls == "E" || cls == "RICHEDIT" || cls == "RichEdit20A" || cls == "RichEdit20W") {
        const multi = st & 4 && h > 16, i = el(multi ? "textarea" : "input", "ed", this.el); if (!multi) i.type = st & 0x20 ? "password" : "text";
        px(i, px0, py, pw, Math.max(ph, multi ? 0 : 18)); if (st & 0x800) i.readOnly = true; if (multi) scrollbars(i);
        if (st & 0x2000) { i.dataset.num = "1"; i.addEventListener("input", () => { if (/\D/.test(i.value)) i.value = i.value.replace(/\D/g, ""); }); }
        c = { el: i, input: i };
      } else if (cls == "C") {
        const cb = new Combo(this.el, (st & 3) == 2 || (st & 3) == 1); px(cb.el, px0, py, pw, 21); c = { el: cb.el, input: cb.input, combo: cb };
      } else if (cls == "msctls_updown32") {
        const e = last.el, u = el("span", "ud", this.el), r = e.style; e.classList.add("spin");
        px(u, parseInt(r.left) + parseInt(r.width) - 17, parseInt(r.top) + 2, 15, parseInt(r.height) - 4);
        const a = el("span", "u", u), b = el("span", "d", u), inp = last.input;
        c = { el: u, min: 0, max: 9999, step: 1 }; const me = c;
        const go = d => { if (inp.disabled) return; const v = Math.min(me.max, Math.max(me.min, (parseInt(inp.value) || 0) + d * me.step)); inp.value = v; inp.dispatchEvent(new Event("input", { bubbles: true })); };
        for (const [z, d] of [[a, 1], [b, -1]]) z.addEventListener("mousedown", ev => { ev.preventDefault(); go(d); let n = 0; const tm = setInterval(() => { if (++n > 6) go(d); }, 60); addEventListener("mouseup", () => clearInterval(tm), { once: true, capture: true }); });
        inp.addEventListener("keydown", ev => { if (ev.key == "ArrowUp") go(1); else if (ev.key == "ArrowDown") go(-1); else return; ev.preventDefault(); });
        last.spin = c;
      } else if (cls == "SysListView32" || cls == "L") {
        const lv = new ListView(this.el, o.lists?.[id] || { header: false, icons: false }); if (cls == "L") lv.el.classList.add("lbx"); else if (!(st & 8)) lv.el.classList.add("hidesel"); px(lv.el, px0, py, pw, ph); c = { el: lv.el, input: lv.el, list: lv };
      } else if (cls == "SysTreeView32") {
        const tv = new TreeView(this.el, { roots: !!(st & 4) }); px(tv.el, px0, py, pw, ph); c = { el: tv.el, input: tv.el, tree: tv };
      } else if (cls == "msctls_trackbar32") {
        const i = el("input", "tb", this.el, { type: "range" }); px(i, px0, py, pw, ph); c = { el: i, input: i };
      } else { c = { el: el("div", "cc", this.el) }; px(c.el, px0, py, pw, ph); }   // custom control: the dialog fills it
      c.id = id; c.x = px0; c.y = py; c.w = pw; c.h = ph; last = cls == "msctls_updown32" ? last : c;
      if (id == -1) this.anon.push(c); else if (this.c[id]) this.anon.push(c); else this.c[id] = c;
      if (o.hide?.includes(id) || (!(st & 0x10000000))) c.el.hidden = true;
      if (st & 0x8000000) this.enable(id, false);
      if (c.input && !(st & 0x10000) && c.button) c.input.tabIndex = -1;
    }
  }
  $(id) { const c = typeof id == "object" ? id : this.c[id]; if (!c) throw new Error(`${this.key}: no control ${id}`); return c; }
  get(id) { const c = this.$(id); return c.combo ? c.combo.value : c.input ? (["checkbox", "radio"].includes(c.input.type) ? c.input.checked : c.input.value) : c.el.textContent; }
  set(id, v) {
    const c = this.$(id);
    if (c.combo) c.combo.value = v;
    else if (c.input && ["checkbox", "radio"].includes(c.input.type)) c.input.checked = !!v;
    else if (c.input && !c.button && !c.list && !c.tree) c.input.value = v ?? "";
    else this.text(id, v);
    return this;
  }
  text(id, s, plain) { const c = this.$(id); c.key = setText(c.label || c.el, s, plain); return this; }
  enable(id, on) { for (const i of [id].flat()) { const c = this.$(i); c.el.toggleAttribute("disabled", !on); if (c.input) { c.input.disabled = !on; c.input.toggleAttribute?.("disabled", !on); } if (c.spin) c.spin.el.toggleAttribute("disabled", !on); if (c.combo && !c.combo.editable) on ? c.el.removeAttribute("disabled") : c.el.setAttribute("disabled", "true"); } return this; }
  show(id, on = true) { for (const i of [id].flat()) { const c = this.$(i); c.el.hidden = !on; if (c.spin) c.spin.el.hidden = !on; } return this; }
  on(id, fn) {
    for (const i of [id].flat()) {
      const c = this.$(i);
      if (c.combo) c.combo.on = fn; else if (c.button) c.el.addEventListener("click", ev => guard(fn, ev));
      else c.input.addEventListener(["checkbox", "radio"].includes(c.input.type) ? "change" : "input", ev => guard(fn, ev));
    }
    return this;
  }
  move(id, dx = 0, dy = 0, dw = 0, dh = 0) { const c = this.$(id), s = c.el.style; s.left = parseInt(s.left) + dx + "px"; s.top = parseInt(s.top) + dy + "px"; s.width = parseInt(s.width) + dw + "px"; s.height = parseInt(s.height) + dh + "px"; return this; }
  focus(id) { const c = this.$(id); (c.input || c.el).focus(); if (c.input?.select) c.input.select(); return this; }
}
export async function guard(fn, ...a) { try { return await fn(...a); } catch (e) { OE.log("dialog error: " + e + "\n" + e.stack); console.error(e); return undefined; } }

/* ---------------------------------------------------------------- window plumbing */
export function size(w, h) { root.style.width = w + "px"; root.style.height = h + "px"; doc.body.style.width = w + "px"; doc.body.style.height = h + "px"; size.w = w; size.h = h; }
export function title(t) { doc.title = t; }
/** the Windows 2000 name of a path (branding, winpaths/): what Explorer and the file dialogs show and accept */
export function winPath(p) {
  const h = Services.dirsvc.get("Home", Ci.nsIFile).path, u = "C:\\home\\" + h.split("/").pop();
  if (p == h || p.startsWith(h + "/")) p = u + p.slice(h.length).replace(/^\/Documents(?=\/|$)/, "/My Documents"); else p = "C:" + p;
  return p.replace(/\//g, "\\");
}
export function msg(text, o = {}) { return OE.messageBox(window, { text, title: "Outlook Express", icon: "warning", buttons: ["OK"], def: 0, ...o }); }
export const ask = (text, o = {}) => OE.messageBox(window, { text, title: "Outlook Express", icon: "question", buttons: ["&Yes", "&No"], def: 0, ...o }) === 0;
/** child dialog; modal by default. Returns the argument object after it closed (result in .result). */
export function child(name, a = {}, o = {}) { a.dlg = name; OE.openDialog(window, "host.xhtml", a, { modal: true, resizable: false, name: "_blank", ...o }); return a; }
export const ui = { ok: null, cancel: () => close(), help: null };
export function close() { window.close(); }
const { caption } = ChromeUtils.importESModule("chrome://paneless-oe/content/dialogs/caption.sys.mjs");
export const cap = { help: false };             // cap.help = true: "?" in the title bar, as the original dialog has
let initial = null;
export const focusFirst = c => { initial = c; };

export async function start(fn, a) {
  if (typeof fn != "function") throw new Error("dialog " + a.dlg + " has no start function");
  await fn(a);
  if (!a.mainwin) {                              // a main window keeps its size, Minimize and Maximize
    window.sizeToContent();
    try { caption(window, { help: cap.help, onhelp: whatsThis }); } catch (e) { OE.log("caption: " + e); }
  }
  const f = initial || [...doc.querySelectorAll(".pg input:not([type=radio]), .pg textarea, .pg menulist, .lv, .tv, .pg button")].find(e => e.offsetParent && !e.disabled && e.tabIndex >= 0);
  f?.focus(); if (f?.select && f.type != "checkbox") f.select();
  root.setAttribute("ready", "1"); a.onready?.(window);
}
/** What's This?: the pointer turns into a question mark; the next click shows the help text of the control */
function whatsThis() {
  root.setAttribute("whatsthis", "1");
  const end = () => { root.removeAttribute("whatsthis"); for (const t of ["mousedown", "mouseup", "click"]) removeEventListener(t, pick, true); removeEventListener("keydown", key, true); };
  const key = ev => { ev.preventDefault(); ev.stopImmediatePropagation(); end(); };
  const pick = ev => {
    ev.preventDefault(); ev.stopImmediatePropagation(); if (ev.type != "click") return; end();
    const t = ev.target.closest("[data-help]"), p = el("div", "wt", doc.body); p.textContent = t?.dataset.help || "No Help topic is associated with this item.";
    px(p, Math.max(2, Math.min(ev.clientX - p.offsetWidth / 2, size.w - p.offsetWidth - 8)), Math.max(2, Math.min(ev.clientY - p.offsetHeight - 4, size.h - p.offsetHeight - 8)));
    const off = e2 => { e2.preventDefault(); e2.stopImmediatePropagation(); p.remove(); removeEventListener("mousedown", off, true); removeEventListener("keydown", off, true); }; addEventListener("mousedown", off, true); addEventListener("keydown", off, true);
  };
  for (const t of ["mousedown", "mouseup", "click"]) addEventListener(t, pick, true); addEventListener("keydown", key, true);
}
/** pop-up menu. items: [{t: "&Text", run, dis, check, bold, sub: [...]}, null = separator]; at: element (o.side = to its right) or mouse event */
export function menu(items, at, o = {}) {
  const pop = xul("menupopup", doc.body, { class: "w2kmenu" });
  const fill = (p, l) => { for (const i of l) {
    if (!i) { xul("menuseparator", p); continue; }
    const k = /&([^&])/.exec(i.t), a = { label: i.t.replace(/&(.)/g, "$1") }; if (k) a.accesskey = k[1]; if (i.dis) a.disabled = "true"; if (i.bold) a.class = "bold"; if (i.key) a.acceltext = i.key;
    if (i.check !== undefined) { a.type = i.radio ? "radio" : "checkbox"; if (i.check) a.checked = "true"; }
    if (i.sub) { const m = xul("menu", p, a); fill(xul("menupopup", m, { class: "w2kmenu" }), i.sub); } else xul("menuitem", p, a).addEventListener("command", ev => { ev.stopPropagation(); guard(i.run); });
  } };
  fill(pop, items); pop.addEventListener("popuphidden", ev => { if (ev.target == pop) { setTimeout(() => pop.remove(), 0); o.closed?.(); } });
  if (at instanceof Event) { at.oeHandled = true; pop.openPopupAtScreen(at.screenX, at.screenY, true); } else pop.openPopup(at, o.side ? "end_before" : "after_start", 0, 0, false, false);
  return pop;
}
const visible = e => e && e.getClientRects().length && getComputedStyle(e).visibility != "hidden";
// underlines and focus rectangles stay hidden until the keyboard is used, the Windows 2000 default
if (OE.cuesAlways()) { root.setAttribute("kbd", "1"); root.setAttribute("kbdfocus", "1"); }
addEventListener("keydown", ev => { if (ev.key == "Alt") root.setAttribute("kbd", "1"); if (ev.key == "Tab" || ev.key.startsWith("Arrow") || ev.key == "Alt") root.setAttribute("kbdfocus", "1"); }, true);
addEventListener("keydown", ev => {
  const t = ev.target, text = t.localName == "textarea" || (t.localName == "input" && !["checkbox", "radio", "range"].includes(t.type));
  if (ev.key == "Escape") { if (doc.querySelector("menupopup[open]")) return; ev.preventDefault(); ui.cancel?.(); return; }
  if (ev.key == "Enter" && !ev.ctrlKey && !ev.altKey) {
    if (t.localName == "textarea" && !t.readOnly) return;
    if (t.localName == "button") return;
    ev.preventDefault(); const b = [...doc.querySelectorAll("button.default")].find(visible); if (b && !b.disabled) b.click(); return;
  }
  if (ev.key == "F1") { ui.help?.(); return; }
  if (ev.ctrlKey && ev.key == "Tab" && ui.tab) { ev.preventDefault(); ui.tab(ev.shiftKey ? -1 : 1); return; }
  if (ev.key.length != 1 || ev.ctrlKey || ev.metaKey || (!ev.altKey && (text || t.closest?.(".lv, .tv, menulist")))) return;
  const k = ev.key.toLowerCase(), l = [...doc.querySelectorAll("[data-key]")].filter(e => e.dataset.key == k && visible(e));
  if (!l.length) return;
  const at = l.findIndex(e => e.contains(doc.activeElement) || e.parentNode == doc.activeElement || e.parentNode.contains(doc.activeElement) && e.parentNode.localName == "label"), h = l[(at + 1) % l.length];
  ev.preventDefault();
  const b = h.closest("button, label.ck, .tab");
  if (b) { if (b.hasAttribute("disabled")) return; const i = b.querySelector("input") || b; i.focus(); if (b.localName == "label" ? !(i.type == "radio" && i.checked) : true) i.click(); return; }
  let n = h.closest(".st, .gb"); while ((n = n?.nextElementSibling)) { const f = n.matches("input, textarea, menulist, .lv, .tv") ? n : n.querySelector?.("input"); if (f && visible(f) && !f.disabled) { f.focus(); f.select?.(); break; } }
}, false);
// in a radio group the arrow keys move and select, as in Windows (the browser does this already); Tab order follows the template
addEventListener("contextmenu", ev => { if (!ev.target.closest("input, textarea") && !ev.oeHandled) ev.preventDefault(); });

/* one-template dialog. ok(page): return false to keep the dialog open */
export function dialog(key, o = {}) {
  const p = new Page(doc.body, key, o); size(p.w, p.h + (o.extraH || 0)); title(o.title ?? p.title);
  if (p.c[2]) p.c[2].el.addEventListener("click", () => ui.cancel());
  if (p.c[1]) p.c[1].el.addEventListener("click", () => guard(async () => { if (await o.ok?.(p) !== false) close(); }));
  return p;
}

/* ---------------------------------------------------------------- tab strip (one or more rows, as SysTabControl32) */
export class Tabs {
  constructor(parent, names, rows, width) {
    this.el = el("div", "tabs", parent); this.width = width; this.cur = 0; this.rowOf = [];
    this.tabs = names.map((n, i) => { const t = el("div", "tab", this.el); setText(el("span", "", t), n, true); t.addEventListener("mousedown", () => this.select(i, true)); return t; });
    this.rows = rows || [names.map((_, i) => i)]; this.el.tabIndex = 0;
    this.el.addEventListener("keydown", ev => { const d = { ArrowRight: 1, ArrowLeft: -1 }[ev.key]; if (d) { ev.preventDefault(); this.step(d, true); } });
  }
  get height() { return this.rows.length * 18 + 2; }
  layout() {
    const R = this.rows, n = R.length, cur = R.findIndex(r => r.includes(this.cur)); const order = [...R.slice(cur + 1), ...R.slice(0, cur + 1)];
    order.forEach((r, k) => {
      const nat = r.map(i => Math.max(this.tabs[i].firstChild.offsetWidth + 12, n > 1 ? 0 : 42)); let extra = n > 1 ? this.width - 4 - nat.reduce((a, b) => a + b, 0) : 0, x = 2;
      r.forEach((i, j) => {
        const add = n > 1 ? Math.floor(extra / (r.length - j)) : 0; extra -= add; const w = nat[j] + add, t = this.tabs[i], s = i == this.cur;
        t.classList.toggle("sel", s); px(t, x - (s ? 2 : 0), 2 + k * 18 - (s ? 2 : 0), w + (s ? 4 : 0), 18 + (s ? 3 : 0)); t.style.zIndex = s ? 3 : 1; x += w;
      });
    });
  }
  select(i, focus) { this.cur = i; this.layout(); this.onselect?.(i); if (focus) this.el.focus(); }
  step(d, focus) { const o = this.rows.flat(), n = o.length; this.select(o[(o.indexOf(this.cur) + d + n) % n], focus); }
}
/* tab control as part of a dialog: page rectangle below the strip */
export class TabBox {
  constructor(parent, x, y, w, h, names, rows) {
    this.box = px(el("div", "tabbox", parent), x, y, w, h); this.strip = new Tabs(this.box, names, rows, w);
    const th = this.strip.height - 1; this.page = px(el("div", "tabpage", this.box), 0, th, w, h - th); this.top = th;
  }
}

/* property sheet: pages [{name, key, art, text, lists, init(page, sheet), leave(page), apply(page)}] */
export class Sheet {
  constructor(o) {
    this.o = o; this.pages = []; this.dirty = false;
    const w = X(o.w), h = Y(o.h), rows = o.rows, n = (rows || [0]).length;
    const bx = 6, by = 7, tw = w + 8, th = n * 18 + 2 - 1;
    const W = tw + 12, H = by + th + h + 6 + 7 + 23 + 7; this.W = W; this.H = H;
    this.tb = new TabBox(doc.body, bx, by, tw, th + h + 6, o.pages.map(p => p.name), rows);
    const labels = [["OK", 1], ["Cancel", 2], ...(o.apply === false ? [] : [["&Apply", 3]])]; this.btn = {};
    labels.forEach(([t, id], i) => { const b = px(el("button", id == 1 ? "default" : "", doc.body, { type: "button" }), W - 6 - 75 - (labels.length - 1 - i) * 81, H - 30, 75, 23); b.classList.add("abs"); setText(el("span", "", b), t); this.btn[id] = b; });
    size(W, H); title(o.title);
    this.btn[1].addEventListener("click", () => guard(async () => { if (await this.apply(true)) close(); }));
    this.btn[2].addEventListener("click", () => ui.cancel());
    this.btn[3]?.addEventListener("click", () => guard(async () => { if (await this.apply()) this.setDirty(false); }));
    this.setDirty(false);
    this.tb.strip.onselect = i => this.show(i);
    ui.tab = d => this.tb.strip.step(d);
    for (const t of ["input", "change", "command"]) this.tb.page.addEventListener(t, ev => { if (!ev.target.closest?.("[data-nodirty]")) this.setDirty(true); });
  }
  setDirty(d) { this.dirty = d; const b = this.btn[3]; if (b) { b.disabled = !d; b.toggleAttribute("disabled", !d); } }
  async page(i) {
    if (this.pages[i]) return this.pages[i];
    const d = this.o.pages[i], p = new Page(this.tb.page, d.key, { dx: 0, dy: 0, ...d }); p.el.classList.add("in"); this.pages[i] = p; p.def = d; p.sheet = this;
    await d.init?.(p, this); return p;
  }
  async show(i) { const p = await this.page(i); this.pages.forEach(q => { if (q) q.el.hidden = q != p; }); this.current = i; p.def.shown?.(p); }
  async open(i = 0) { const keep = this.dirty; for (let k = 0; k < this.o.pages.length; k++) { const p = await this.page(k); p.el.hidden = true; } this.setDirty(keep); this.tb.strip.select(i); await this.show(i); focusFirst(this.tb.strip.el); }
  async apply(ok) {
    for (let i = 0; i < this.pages.length; i++) { const p = this.pages[i]; if (p?.def.check && await p.def.check(p, this) === false) { this.tb.strip.select(i); return false; } }
    if (!this.dirty && !this.o.always) return true;
    for (const p of this.pages) if (p) await p.def.apply?.(p, this);
    try { Services.prefs.savePrefFile(null); } catch (e) {}
    await this.o.applied?.(this, ok); return true;
  }
}

/* wizard: 497 px wide client, white header with bold title and art, etched lines, < Back / Next > / Cancel */
export class Wizard {
  constructor(o) {
    this.o = o; this.pages = {}; this.stack = []; const W = 497, bodyH = Y(156), HH = 58;
    this.W = W; this.head = px(el("div", "wzh", doc.body), 0, 0, W, HH); this.ttl = el("div", "wzt", this.head); el("div", "wza", this.head);
    px(el("div", "ln", doc.body), 0, HH, W, 2); this.top = HH + 2 + 9;                       // measured on real OE 5 / Win2K screenshots (refs/ntnu-oe-setup*.jpg)
    this.lineY = this.top + bodyH + 12; px(el("div", "ln", doc.body), 0, this.lineY, W, 2);
    const by = this.lineY + 14, R = W - 10; this.b = {};
    for (const [id, t, x] of [["back", "< &Back", R - 75 * 3 - 10], ["next", "&Next >", R - 75 * 2 - 10], ["cancel", "Cancel", R - 75]]) { const b = px(el("button", "abs", doc.body, { type: "button" }), x, by, 75, 23); setText(el("span", "", b), t); this.b[id] = b; }
    this.b.next.classList.add("default"); size(W, by + 23 + 10); title(o.title);
    this.b.back.addEventListener("click", () => guard(() => this.back())); this.b.next.addEventListener("click", () => guard(() => this.next())); this.b.cancel.addEventListener("click", () => ui.cancel());
    ui.cancel = () => guard(() => this.cancel());
  }
  add(id, key, ttl, d = {}) { const p = new Page(doc.body, key, d); p.el.classList.add("abs", "wz"); px(p.el, 11, this.top); p.el.hidden = true; this.pages[id] = p; p.ttl = ttl; p.def = d; p.id = id; return p; }
  async show(id, back) {
    if (this.cur && !back) this.stack.push(this.cur.id);
    if (this.cur) this.cur.el.hidden = true;
    const p = this.cur = this.pages[id]; p.el.hidden = false; this.ttl.textContent = p.ttl;
    this.enable("back", this.stack.length > 0); setText(this.b.next.firstChild, p.def.last ? "Finish" : "&Next >"); this.enable("next", true);
    await p.def.shown?.(p, back); const f = [...p.el.querySelectorAll("input:not([type=radio]), menulist")].find(e => visible(e) && !e.disabled); if (p.def.focus) p.focus(p.def.focus); else if (f) { f.focus(); f.select?.(); } else this.b.next.focus();
  }
  enable(b, on) { this.b[b].disabled = !on; this.b[b].toggleAttribute("disabled", !on); }
  busy(on) { root.toggleAttribute("busy", on); this.enable("next", !on); this.enable("back", !on && this.stack.length > 0); }
  async back() { if (!this.stack.length) return; await this.show(this.stack.pop(), true); }
  async next() { const p = this.cur, r = await p.def.next?.(p); if (r === false || r == null) return; if (r === true) { this.done = true; close(); return; } await this.show(r); }
  async cancel() { if (await this.o.cancel?.() === false) return; close(); }
}
