/* PANELESS Outlook Express: menu bars, menus, toolbars, status-bar prompts and keyboard shortcuts for the main, message and
 * compose windows. Everything runs command ids through OE.run (oe.sys.mjs), so a missing command only greys its item. */
import { MENUS, KEYS } from "chrome://paneless-oe/content/oe-menus.sys.mjs";

const dyn = new Map();
const bars = new WeakMap();        // window -> {buttons, promptEl, timer}
const st = win => { if (!bars.has(win)) bars.set(win, { buttons: [] }); return bars.get(win); };

export const UI = {
  MENUS, KEYS,
  /** Contents of a submenu that depends on the moment. fn(win) -> [items] put before the fixed ones, or {before, after}. */
  registerDyn(name, fn) { dyn.set(name, fn); },

  dynItems(name, win) { const d = dyn.get(name)?.(win) || []; return Array.isArray(d) ? d : [...(d.before || []), ...(d.after || [])]; },

  // ---- menus. Item: 0 = separator, {l: "&Label", k: "Ctrl+X", c: command, arg, p: prompt, r: radio, sub: [...], dyn, on: checked, off: disabled}
  fill(OE, win, popup, items) {
    popup.replaceChildren();
    let sep = true;
    for (const i of items) {
      if (i === 0) { if (!sep) popup.append(popup.ownerDocument.createXULElement("menuseparator")); sep = true; continue; }
      if ((i.c && OE.state(i.c, "hidden", win)) || OE.menuHidden?.(i)) continue;
      sep = false;
      popup.append(this.item(OE, win, i, popup.ownerDocument));
    }
    if (sep) popup.lastElementChild?.localName == "menuseparator" && popup.lastElementChild.remove();
  },
  item(OE, win, i, doc) {
    const { label, key } = OE.amp((i.c && OE.state(i.c, "label", win)) || i.l || "");
    const sub = i.sub || i.dyn;
    const m = doc.createXULElement(sub ? "menu" : "menuitem");
    m.setAttribute("label", label);
    if (key) m.setAttribute("accesskey", key);
    if (i.k) m.setAttribute("acceltext", i.k);
    if (i.p) m.oePrompt = i.p;
    if (i.icon && !sub) { m.setAttribute("class", "menuitem-iconic"); m.setAttribute("image", i.icon); }
    if (sub) { m.append(this.lazy(OE, win, doc, i)); if (i.off) m.setAttribute("disabled", "true"); return m; }
    const on = i.on ?? OE.state(i.c, "checked", win);
    if (i.r || on !== undefined) { m.setAttribute("type", i.r ? "radio" : "checkbox"); m.setAttribute("autocheck", "false"); if (on) m.setAttribute("checked", "true"); }
    if (i.off || (i.c ? !OE.enabled(i.c, win) : !i.fn)) m.setAttribute("disabled", "true");
    m.addEventListener("command", e => {
      e.stopPropagation();
      if (i.fn) { try { i.fn(win, e); } catch (x) { OE.err("menu " + label, x); } } else OE.run(i.c, win, i.arg);
      this.refresh(win);
    });
    return m;
  },
  /** A menupopup that is filled each time it opens. */
  lazy(OE, win, doc, i) {
    const p = doc.createXULElement("menupopup");
    p.addEventListener("popupshowing", e => {
      if (e.target != p) return;
      let items = i.sub || [];
      if (i.dyn) {
        let d = [];
        try { d = dyn.get(i.dyn)?.(win) || []; } catch (x) { OE.err("menu " + i.dyn, x); }
        items = Array.isArray(d) ? [...d, ...items] : [...(d.before || []), ...items, ...(d.after || [])];
      }
      this.fill(OE, win, p, items);
      if (!p.childElementCount) p.append(this.item(OE, win, { l: "(empty)", off: true }, doc));
      // the shortcuts form a column of their own: as wide as the widest one
      const acc = [...p.children].map(c => c.getAttribute("acceltext")).filter(Boolean);
      if (acc.length) { const g = (win.oeText ??= Object.assign(win.document.createElementNS("http://www.w3.org/1999/xhtml", "canvas").getContext("2d"), { font: '11px "PANELESS Tahoma 11", Tahoma' })); p.style.setProperty("--accw", Math.ceil(Math.max(...acc.map(a => g.measureText(a).width))) + "px"); }
    });
    return p;
  },
  /** Put the Outlook Express menus into a XUL <menubar>; Thunderbird's own menus are parked (hidden) so its code still finds them. */
  menubar(OE, win, bar, items) {
    const doc = bar.ownerDocument;
    const park = OE.el(doc, "xul:box", { id: "oe-parked", hidden: true });
    park.append(...bar.childNodes);
    bar.after(park);
    for (const i of items) {
      const { label, key } = OE.amp(i.l);
      const m = OE.el(doc, "xul:menu", { label, accesskey: key, class: "oe-menu" });
      m.append(this.lazy(OE, win, doc, i));
      bar.append(m);
    }
    const prompt = e => this.prompt(win, e.type == "DOMMenuItemActive" ? e.target.oePrompt || " " : null);
    bar.addEventListener("DOMMenuItemActive", prompt);
    bar.addEventListener("DOMMenuItemInactive", prompt);
    bar.addEventListener("popuphidden", () => this.prompt(win, null));
    OE.onPlain(() => { if (park.isConnected) { bar.replaceChildren(...park.childNodes); park.remove(); } });
  },
  /** Open a menu: at an element (after_start) or at a mouse event. */
  open(OE, win, items, at, onHidden, pos = "after_start") {
    const doc = at.target ? at.target.ownerDocument : at.ownerDocument;
    const p = this.lazy(OE, win, doc, { sub: items });
    (doc.querySelector("popupset") || doc.body || doc.documentElement).append(p);
    p.addEventListener("popuphidden", e => { if (e.target == p) { doc.defaultView.setTimeout(() => p.remove(), 0); onHidden?.(); } });
    if (at.target) p.openPopupAtScreen(at.screenX, at.screenY, true, at.type ? at : null); else p.openPopup(at, pos, 0, 0, false, false);
    return p;
  },

  // ---- toolbar. def: 0 = separator, {c: command, n: cell, l: label, tip, drop: items or menu name, when(win)}
  toolbar(OE, win, host, def, menuCtx = true) {
    const doc = host.ownerDocument, s = st(win);
    host.classList.add("oe-tb");
    host.append(OE.el(doc, "div", { class: "oe-grip" }));
    let group = null;
    const close = () => { group = OE.el(doc, "div", { class: "oe-tbgroup" }); host.append(group); };
    close();
    for (const d of def) {
      if (d === 0) { close(); continue; }
      const b = OE.el(doc, "div", { class: "oe-btn" + (d.drop ? " oe-hasdrop" : ""), title: d.tip || null, role: "button", "aria-label": d.l || d.tip },
        OE.el(doc, "div", { class: "oe-btn-main" }, OE.el(doc, "i", { class: "oe-ico", style: "--n:" + d.n }), d.l ? OE.el(doc, "span", {}, d.l) : null));
      const main = b.firstChild;
      main.addEventListener("click", e => { if (e.button == 0 && !b.hasAttribute("disabled")) { OE.run(d.c, win, d.arg); this.refresh(win); } });
      if (d.drop) {
        const drop = OE.el(doc, "div", { class: "oe-btn-drop" });
        b.append(drop);
        const show = () => {
          if (b.hasAttribute("disabled") && !d.dropAlways) return;
          b.setAttribute("open", "true");
          this.open(OE, win, typeof d.drop == "string" ? MENUS[d.drop] : typeof d.drop == "function" ? d.drop(win) : d.drop, b, () => b.removeAttribute("open"));
        };
        drop.addEventListener("mousedown", e => { if (e.button == 0) show(); });
        if (d.onlyDrop) main.addEventListener("mousedown", e => { if (e.button == 0) show(); });
      }
      b.addEventListener("mousedown", e => e.preventDefault());     // the focus stays in the list or message
      s.buttons.push({ d, b });
      group.append(b);
    }
    host.addEventListener("contextmenu", e => { e.preventDefault(); if (menuCtx) this.open(OE, win, MENUS.toolbarContext, e); });
    // buttons that do not fit go behind the >> mark at the right end
    const more = OE.el(doc, "div", { class: "oe-more", hidden: "hidden" });
    more.addEventListener("mousedown", e => {
      if (e.button) return;
      e.preventDefault();
      this.open(OE, win, defs().filter(x => x.b.hasAttribute("over") && !x.b.hidden).map(({ d }) => (d.onlyDrop || (d.drop && !d.c) ? { l: d.l, sub: typeof d.drop == "string" ? MENUS[d.drop] : d.drop(win) } : { l: d.l || d.tip, c: d.c, arg: d.arg })), more);
    });
    host.append(more);
    const defs = () => s.buttons.filter(x => host.contains(x.b));
    const fit = () => {
      const end = host.getBoundingClientRect().right - 12;
      let over = false;
      for (const x of defs()) x.b.removeAttribute("over");
      for (const x of defs()) { if (x.b.hidden) continue; over = over || x.b.getBoundingClientRect().right > end; if (over) x.b.setAttribute("over", "true"); }
      more.hidden = !over;
    };
    new win.ResizeObserver(fit).observe(host);
    s.fits = [...(s.fits || []), fit];
    s.OE = OE;
    this.refresh(win);
  },
  /** Re-evaluate the toolbar buttons (coalesced). */
  refresh(win) {
    const s = bars.get(win);
    if (!s?.buttons.length || s.timer) return;
    s.timer = win.setTimeout(() => {
      s.timer = 0;
      if (win.closed || s.OE.plain) return;
      for (const { d, b } of s.buttons) {
        b.toggleAttribute("disabled", !s.OE.enabled(d.c, win));
        if (d.when) b.hidden = !d.when(win);
        const on = s.OE.state(d.c, "checked", win);
        b.toggleAttribute("pressed", !!on && !d.nopress);
        if (d.label) { const l = d.label(win); if (l != b.querySelector("span").textContent) b.querySelector("span").textContent = l; }
      }
      for (const g of new Set(s.buttons.map(x => x.b.parentNode))) g.hidden = [...g.children].every(c => c.hidden);
      const key = s.buttons.map(x => (x.b.hidden ? 0 : 1)).join("");
      if (key != s.key) { s.key = key; for (const f of s.fits || []) f(); }
      s.after?.();
    }, 30);
  },
  onRefresh(win, fn) { st(win).after = fn; },

  // ---- drop-down combo box: {id, width, items() -> [{l, v, style}], value() -> text, set(v), editable, rows}
  combo(OE, win, host, o) {
    const doc = host.ownerDocument, el = (t, a, ...k) => OE.el(doc, t, a, ...k);
    const text = el("input", { type: "text", class: "oe-combo-text", readonly: o.editable ? null : "readonly", tabindex: "-1", "aria-label": o.tip }), arrow = el("div", { class: "oe-combo-arrow" });
    const box = el("div", { class: "oe-combo", id: o.id, title: o.tip || null, style: `width:${o.width}px` }, text, arrow);
    const list = el("div", { class: "oe-combo-list" }), pop = el("xul:panel", { class: "oe-combo-pop", noautofocus: "true", consumeoutsideclicks: "true", level: "parent", animate: "false" });
    pop.append(list); (doc.querySelector("popupset") || doc.body || doc.documentElement).append(pop); host.append(box);
    const hi = r => { for (const c of list.children) c.classList.toggle("selected", c == r); r?.scrollIntoView({ block: "nearest" }); };
    const pick = r => { pop.hidePopup(); if (r) { try { o.set(r.oeValue); } catch (e) { OE.err("combo", e); } box.oeUpdate(); } };
    const show = () => {
      if (box.hasAttribute("disabled")) return;
      const cur = o.value();
      list.replaceChildren(...o.items().map(i => { const r = el("div", { class: "oe-combo-item", style: i.style || null }, i.l); r.oeValue = i.v; r.addEventListener("mousemove", () => hi(r)); r.addEventListener("mouseup", () => pick(r)); return r; }));
      list.style.maxHeight = (o.rows || 12) * 14 + 2 + "px"; list.style.minWidth = box.getBoundingClientRect().width + "px";
      pop.openPopup(box, "after_start", 0, 0, false, false);
      hi([...list.children].find(r => r.textContent == cur));
    };
    box.addEventListener("mousedown", e => { if (e.button) return; if (e.target == text && o.editable) return; e.preventDefault(); pop.state == "open" ? pop.hidePopup() : show(); });
    // the open list answers to the arrow keys, Enter and the first letter of an entry
    const keys = e => {
      const l = [...list.children], i = l.findIndex(c => c.classList.contains("selected")), go = n => hi(l[Math.max(0, Math.min(l.length - 1, n))]);
      const f = { ArrowDown: () => go(i + 1), ArrowUp: () => go(i - 1), PageDown: () => go(i + (o.rows || 12)), PageUp: () => go(i - (o.rows || 12)), Home: () => go(0), End: () => go(l.length - 1), Enter: () => pick(l[i]), Escape: () => pop.hidePopup() }[e.key]
        || (e.key.length == 1 && !e.ctrlKey && !e.altKey && (() => { const k = e.key.toLowerCase(), n = [...l.slice(i + 1), ...l.slice(0, i + 1)].find(c => c.textContent.toLowerCase().startsWith(k)); if (n) hi(n); }));
      if (f) { e.preventDefault(); e.stopImmediatePropagation(); f(); }
    };
    pop.addEventListener("popupshown", () => { box.setAttribute("open", "true"); win.addEventListener("keydown", keys, true); list.querySelector(".selected")?.scrollIntoView({ block: "nearest" }); });
    pop.addEventListener("popuphidden", () => { box.removeAttribute("open"); win.removeEventListener("keydown", keys, true); });
    text.addEventListener("keydown", e => { if (e.key == "Enter") { e.preventDefault(); o.set(text.value); box.oeUpdate(); } });
    box.oeUpdate = () => { const v = o.value(); if (text.value != v && doc.activeElement != text) text.value = v; };
    box.oeUpdate();
    return box;
  },

  // ---- status bar
  /** The status bar: panes [{id, flex, text, icon}]. The first one also shows menu prompts and link addresses. */
  statusbar(OE, win, host, panes) {
    const doc = host.ownerDocument;
    host.classList.add("oe-status");
    for (const p of panes) {
      const e = OE.el(doc, "div", { id: p.id, class: "oe-pane" + (p.icon ? " oe-icon-" + p.icon : "") }, OE.el(doc, "span", {}, p.text || ""));
      if (p.flex) e.style.flex = p.flex;
      if (p.dbl) e.addEventListener("dblclick", () => OE.run(p.dbl, win));
      host.append(e);
    }
    host.append(OE.el(doc, "div", { class: "oe-sizegrip" }));
    st(win).promptEl = OE.el(doc, "div", { class: "oe-prompt", hidden: "hidden" });
    host.append(st(win).promptEl);
  },
  /** Show a menu prompt or link address across the status bar; null = back to the panes. */
  prompt(win, text) {
    const e = bars.get(win)?.promptEl;
    if (!e) return;
    e.hidden = text === null || text === "";
    e.textContent = text || "";
  },

  /** Windows 2000 hides the underlined letters until Alt or F10 is pressed (Display Properties > Effects). The letters work all the time:
   * only the drawing is switched, on the label inside each item. */
  cues(OE, win) {
    const doc = win.document, root = doc.documentElement;
    const paint = box => {
      const on = root.hasAttribute("oe-keys");
      for (const m of box.children) {
        const key = m.getAttribute("accesskey");
        if (key) for (const l of m.children) if (l.localName == "label" && !l.classList.contains("menu-accel")) { if (on) l.setAttribute("accesskey", key); else l.removeAttribute("accesskey"); }
      }
    };
    const set = on => {
      on ||= OE.cuesAlways();                 // that setting is cleared
      if (root.hasAttribute("oe-keys") == on) return;
      root.toggleAttribute("oe-keys", on);
      for (const b of doc.querySelectorAll("menubar, menupopup[state=open]")) paint(b);
    };
    win.addEventListener("keydown", e => { if (e.key == "Alt" || e.key == "F10" || e.key == "ContextMenu") set(true); }, true);
    win.addEventListener("mousedown", () => set(false), true);
    win.addEventListener("blur", e => { if (e.target == win || e.target == doc) set(false); }, true);
    win.addEventListener("DOMMenuBarInactive", () => set(false), true);
    win.addEventListener("popupshowing", e => { if (e.target.localName == "menupopup") { paint(e.target); win.requestAnimationFrame(() => paint(e.target)); } });
    for (const b of doc.querySelectorAll("menubar")) { paint(b); win.setTimeout(() => paint(b), 0); }
    set(false);
    win.addEventListener("activate", () => set(false));
  },

  // ---- keyboard. keys: [[key, "SCA" modifiers, command]...] (from the original accelerator tables)
  keys(OE, win, keys, keysets) {
    const NAMES = { VK_DELETE: "Delete", VK_RETURN: "Enter", VK_ESCAPE: "Escape", VK_LEFT: "ArrowLeft", VK_RIGHT: "ArrowRight" };
    const map = new Map();
    for (const [k, mod, c] of keys) {
      const m = (mod.includes("C") ? "C" : "") + (mod.includes("S") ? "S" : "") + (mod.includes("A") ? "A" : "");
      map.set(m + ":" + (NAMES[k] || k.replace("VK_", "")).toUpperCase(), c);
    }
    // Thunderbird's own shortcuts are switched off, except editing, pane switching and zoom
    const off = [];
    for (const id of keysets) {
      for (const k of win.document.getElementById(id)?.querySelectorAll("key") || []) {
        if (k.getAttribute("internal") == "true" || /TAB|F6/.test(k.getAttribute("keycode") || "") ||
            /^(key_(undo|redo|cut|copy|paste|delete|selectAll|devtools.*|errorConsole|fullZoom.*)|cmd_shiftDelete)$/.test(k.id) || k.parentNode.id == "viewZoomKeys") continue;
        if (!k.hasAttribute("disabled")) { k.setAttribute("disabled", "true"); off.push(k); }
      }
    }
    let barActive = false;
    win.addEventListener("DOMMenuBarActive", () => { barActive = true; }, true);
    win.addEventListener("DOMMenuBarInactive", () => win.setTimeout(() => { barActive = false; }, 0), true);
    const popupOpen = () => {
      const docs = [win.document]; let f = win.document.activeElement;
      while (f?.contentDocument) { docs.push(f.contentDocument); f = f.contentDocument.activeElement; }
      return docs.some(d => [...d.querySelectorAll("menupopup, panel")].some(p => p.state == "open" || p.state == "showing"));
    };
    const on = e => {
      if (OE.plain || e.defaultPrevented || e.metaKey) return;
      let k = e.key == ">" ? "." : e.key == "<" ? "," : e.key;
      if (k.length == 1) k = k.toUpperCase();
      const c = map.get((e.ctrlKey ? "C" : "") + (e.shiftKey ? "S" : "") + (e.altKey ? "A" : "") + ":" + k.toUpperCase());
      if (!c) return;
      if (barActive || popupOpen()) return;                      // Esc, letters and arrows belong to the open menu or list
      const plainKey = !e.ctrlKey && !e.altKey;
      let f = win.document.activeElement;                       // the innermost focused element
      while (f?.contentDocument && f.contentDocument.activeElement) f = f.contentDocument.activeElement;
      const inField = f && (/^(input|textarea|search-bar)$/.test(f.localName) || f.isContentEditable);
      if (plainKey && inField && k != "Escape" && !/^F\d/.test(k)) return;
      if (!OE.enabled(c, win) && (plainKey || k == "Enter")) return;
      e.preventDefault(); e.stopPropagation();
      if (!e.repeat || /^go\./.test(c)) OE.run(c, win);
      this.refresh(win);
    };
    win.addEventListener("keydown", on, true);
    OE.onPlain(() => { for (const k of off) k.removeAttribute("disabled"); win.removeEventListener("keydown", on, true); });
  },
};
