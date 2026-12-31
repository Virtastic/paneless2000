/* Date, time and colour fields of web pages as Windows 2000 has them (the look: skin/forms.css, scrollbars.css and calendar.css).
 *   PanelessDatesChild   the up/down buttons of a time field, in the page's process. They do what the arrow keys do in the part of the time that has
 *                        the focus, through Firefox's own field: limits, "input" and "change" are its. No messages, nothing is read from the page.
 *   calendar(win)        the month calendar: click the month for the list of months, the year for a box with up/down buttons, "Today" at the bottom
 *   colors()             "Color" (comdlg32) instead of GTK's box for a colour field */
const H = "http://www.w3.org/1999/xhtml", err = (t, e) => { try { Services.console.logStringMessage("paneless-ie5: " + t + ": " + e + "\n" + (e?.stack || "")); } catch (x) {} };
const Base = globalThis.JSWindowActorChild || class {};

export class PanelessDatesChild extends Base {
  handleEvent(ev) {
    if (ev.type == "mousedown") this.press(ev); else if (ev.type != "mouseout" || !ev.relatedTarget) this.stop();
  }
  press(ev) {
    const t = ev.originalTarget, win = this.contentWindow; if (!win || !ev.isTrusted || ev.button || ev.defaultPrevented || t?.id != "input-box-wrapper") return;
    const root = t.getRootNode(), input = root.host; if (input?.localName != "input" || input.type != "time" || root != input.openOrClosedShadowRoot || input.matches(":disabled, :read-only")) return;
    const r = t.getBoundingClientRect(), rtl = win.getComputedStyle(t).direction == "rtl", x = rtl ? ev.clientX - r.left : r.right - ev.clientX; if (x < 0 || x > 16) return;
    ev.preventDefault();                                          // the part of the time keeps the focus
    const up = ev.clientY < r.top + r.height / 2; const part = () => root.querySelector(".datetime-edit-field:focus"); let field = part();   // (activeElement is empty here)
    if (!field) { field = root.querySelector(".datetime-edit-field"); field?.focus(); } if (!field) return;
    let widget; try { widget = this.manager.getActor("UAWidgets").widgets.get(input)?.widget; } catch (e) {} if (!widget) return;
    this.stop(); this.wrap = t; t.setAttribute("paneless-down", up ? "up" : "down");
    const step = () => {
      if (!input.isConnected || input.matches(":disabled, :read-only")) { this.stop(); return; }
      const f = part() || field;
      widget.handleKeyboardNav(Cu.cloneInto({ originalTarget: f, key: up ? "ArrowUp" : "ArrowDown" }, widget, { wrapReflectors: true }));
    };
    step(); const again = () => { step(); if (this.wrap) this.timer = win.setTimeout(again, 100); }; if (this.wrap) this.timer = win.setTimeout(again, 500);
  }
  stop() { if (this.timer) this.contentWindow?.clearTimeout(this.timer); this.timer = 0; try { this.wrap?.removeAttribute("paneless-down"); } catch (e) {} this.wrap = null; }
  didDestroy() { this.wrap = null; }
}

export function calendar(win) {
  const doc = win.document, P = win.DatePicker?.prototype; if (!P?._update || !P.init) return;
  const init = P.init, update = P._update; let me;
  P.init = function (props) { me = this; if (props?.type != "time") try { build(); } catch (e) { err("calendar", e); } return init.call(this, props); };
  P._update = function (o) { const r = update.call(this, o); try { if (year && !year.hidden && win.document.activeElement != box) box.value = shown().getUTCFullYear(); } catch (e) {} return r; };
  const shown = () => me.state.dateKeeper.state.dateObj, turn = n => { if (n) me.state.setMonthByOffset(n); };
  let year, box;
  const toYear = y => { if (y >= 1 && y <= 9999) turn((y - shown().getUTCFullYear()) * 12); };
  function build() {
    if (year) return;
    const mk = (tag, id, to) => { const e = doc.createElementNS(H, tag); if (id) e.id = id; to.append(e); return e; };
    const { root, monthYear, monthYearNav, daysView, buttonPrev } = me.context;
    /* the year */
    year = mk("div", "paneless-year", monthYearNav); year.hidden = true; box = mk("input", "", year); box.maxLength = 4; box.setAttribute("aria-label", "Year");
    const close = keep => { if (year.hidden) return; year.hidden = true; if (keep && /^\d+$/.test(box.value)) toYear(+box.value); };
    [1, -1].forEach(d => {
      const b = mk("span", "", year); b.setAttribute("aria-hidden", "true"); let timer; const off = () => { win.clearTimeout(timer); b.removeAttribute("down"); };
      b.addEventListener("mousedown", () => { b.setAttribute("down", ""); const go = wait => { box.value = Math.min(9999, Math.max(1, (parseInt(box.value) || shown().getUTCFullYear()) + d)); toYear(+box.value); timer = win.setTimeout(go, wait, 100); }; go(500); });
      for (const k of ["mouseup", "mouseleave"]) b.addEventListener(k, off); win.addEventListener("mouseup", off);
    });
    box.addEventListener("keydown", ev => {
      ev.stopPropagation(); const d = { ArrowUp: 1, ArrowDown: -1 }[ev.key];
      if (d) { ev.preventDefault(); toYear((parseInt(box.value) || shown().getUTCFullYear()) + d); box.value = shown().getUTCFullYear(); }
      else if (ev.key == "Enter" || ev.key == "Escape" || ev.key == "Tab") { ev.preventDefault(); close(ev.key != "Escape"); me.components.calendar.focusDay(); }
      else if (ev.key.length == 1 && !ev.ctrlKey && !/\d/.test(ev.key)) ev.preventDefault();
    });
    // the picker keeps the focus where it is on every click (preventDefault on the document): not in this box; a click anywhere else ends it
    year.addEventListener("mousedown", ev => { ev.stopPropagation(); if (ev.target != box) ev.preventDefault(); });
    win.addEventListener("mousedown", ev => { if (!year.contains(ev.target)) close(true); }, true);
    /* the month */
    const months = () => {
      const panel = win.browsingContext.embedderElement?.closest("panel"), D = panel?.ownerDocument; if (!panel) return;
      panel.querySelector("#paneless-months")?.remove(); const menu = D.createXULElement("menupopup"); menu.id = "paneless-months"; const now = shown().getUTCMonth(), name = new Intl.DateTimeFormat(me.state.locale, { month: "long", timeZone: "UTC" });
      for (let m = 0; m < 12; m++) { const i = D.createXULElement("menuitem"); i.setAttribute("label", name.format(new Date(Date.UTC(2000, m, 1)))); i.addEventListener("command", () => turn(m - now)); menu.append(i); }
      menu.addEventListener("popuphidden", ev => { ev.stopPropagation(); menu.remove(); }); for (const k of ["popupshowing", "popupshown", "popuphiding"]) menu.addEventListener(k, ev => ev.stopPropagation());
      panel.append(menu); return menu;
    };
    const part = ev => {                                           // which half of "February 2000" was clicked
      const t = monthYear.firstChild, m = /\d+/.exec(t?.data || ""); if (!m) return "month";
      const r = doc.createRange(); r.setStart(t, m.index); r.setEnd(t, m.index + m[0].length); const b = r.getBoundingClientRect(); return ev.clientX >= b.left - 2 && ev.clientX <= b.right + 2 ? "year" : "month";
    };
    const openYear = () => {
      const t = monthYear.firstChild, m = /\d+/.exec(t.data), r = doc.createRange(); r.setStart(t, m.index); const b = r.getBoundingClientRect(), n = monthYearNav.getBoundingClientRect();
      year.style.left = Math.round(b.left - n.left) - 3 + "px"; box.value = shown().getUTCFullYear(); year.hidden = false; box.focus(); box.select();
    };
    const openMonths = (x, y, byKey) => { const m = months(); if (!m) return; m.openPopupAtScreen(win.mozInnerScreenX + x, win.mozInnerScreenY + y, false); if (byKey) m.addEventListener("popupshown", () => m.ownerGlobal.windowUtils && (m.activeChild = m.children[shown().getUTCMonth()]), { once: true }); };
    monthYear.setAttribute("aria-haspopup", "menu");
    // Firefox's own wheels for month and year stay closed: this comes first and ends the click
    monthYearNav.addEventListener("click", ev => { if (ev.target != monthYear) return; ev.stopPropagation(); if (part(ev) == "year") openYear(); else openMonths(ev.clientX, ev.clientY); }, true);
    root.addEventListener("keydown", ev => {
      const stop = () => { ev.stopPropagation(); ev.preventDefault(); }, b = monthYear.getBoundingClientRect();
      if (ev.target == monthYear && (ev.key == "Enter" || ev.key == " " || ev.key == "ArrowDown")) { stop(); openMonths(b.left, b.bottom, true); }
      else if (ev.key == "Tab" && !ev.shiftKey && daysView.contains(ev.target)) { stop(); today.focus(); }            // Firefox goes to its "Clear" here
      else if (ev.target == today && (ev.key == "Enter" || ev.key == " ")) { stop(); toToday(); }
      else if (ev.target == today && ev.key == "Tab" && !ev.shiftKey) { stop(); buttonPrev.focus(); }
    }, true);
    /* today */
    const today = mk("button", "paneless-today", root), n = new Date(), day = new Date(Date.UTC(n.getFullYear(), n.getMonth(), n.getDate()));
    today.textContent = "Today: " + new Intl.DateTimeFormat(me.props?.locale || Services.locale.webExposedLocales[0], { year: "numeric", month: "numeric", day: "numeric", timeZone: "UTC" }).format(day);
    const toToday = () => {
      turn((day.getUTCFullYear() - shown().getUTCFullYear()) * 12 + day.getUTCMonth() - shown().getUTCMonth());
      const d = me.state.days.find(x => x.dateObj.getTime() == day.getTime()); if (d?.enabled) me.state.setSelection(day);       // outside the page's limits: only shown
    };
    today.addEventListener("click", toToday);
  }
}

/** The colour field asks the program for a box; Windows 2000's is the one of Paint and Display Properties. What cannot run it leaves Firefox's own in place. */
const PROGRAM = "/usr/lib/paneless/iecolor", CONTRACT = "@mozilla.org/colorpicker;1";
export function colors() {
  const Ci = Components.interfaces, f = Components.classes["@mozilla.org/file/local;1"].createInstance(Ci.nsIFile); f.initWithPath(PROGRAM); if (!f.exists() || !f.isExecutable()) return null;
  const { Subprocess } = ChromeUtils.importESModule("resource://gre/modules/Subprocess.sys.mjs"), id = Components.ID("{0d6f3c1e-5b52-4c0e-9a1f-7a3b2f1c9e25}"), R = Components.manager.QueryInterface(Ci.nsIComponentRegistrar);
  class Picker {
    QueryInterface = ChromeUtils.generateQI(["nsIColorPicker"]);
    init(bc, title, color) { this.color = /^#[0-9a-f]{6}$/i.test(color) ? color : "#000000"; }
    open(back) {
      (async () => {
        let c = ""; try { const p = await Subprocess.call({ command: PROGRAM, arguments: [this.color], stderr: "ignore" }); let t; while ((t = await p.stdout.readString())) c += t; } catch (e) { err("Color", e); }
        c = c.trim(); back.done(/^#[0-9a-f]{6}$/.test(c) ? c : "");
      })();
    }
  }
  const factory = { createInstance: iid => new Picker().QueryInterface(iid), QueryInterface: ChromeUtils.generateQI(["nsIFactory"]) };
  R.registerFactory(id, "Color", CONTRACT, factory); return factory;
}
