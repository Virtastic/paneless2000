/* The reminder window of an appointment, drawn with Windows 2000 controls. Thunderbird's own window and list stay underneath and do the work: which
 * reminders are due, Snooze, Dismiss, the title, and closing the window (which is a Snooze of 5 minutes). No picture of Outlook 2000's window was
 * found; the layout is ours and has only what works here. There is no "Open Item": Outlook Express has no appointment window, so the time, the place
 * and the notes are shown in this one. */
const URL = /^chrome:\/\/calendar\/content\/calendar-alarm-dialog\.xhtml/;
const TIMES = [5, 10, 15, 30, 45, 60, 120, 240, 480, 1440, 2880, 4320, 5760, 10080, 20160];
const span = m => { const [n, u] = m % 10080 == 0 ? [m / 10080, "week"] : m % 1440 == 0 ? [m / 1440, "day"] : m % 60 == 0 ? [m / 60, "hour"] : [m, "minute"]; return `${n} ${u}${n == 1 ? "" : "s"}`; };
let OE, last = 5;

function when(win, item) {
  const d = item.startDate || item.entryDate || item.dueDate; if (!d) return "";
  const day = `${d.month + 1}/${d.day}/${d.year}`; if (d.isDate) return day;
  const t = d.getInTimezone(win.cal.dtz.defaultTimezone); return `${t.month + 1}/${t.day}/${t.year} ${t.hour % 12 || 12}:${String(t.minute).padStart(2, "0")} ${t.hour < 12 ? "AM" : "PM"}`;
}

function build(win, doc) {
  const real = doc.getElementById("alarm-richlist"), all = doc.getElementById("alarm-dismiss-all-button"); if (!real || !all || typeof win.onDismissAllAlarms != "function") throw new Error("reminder window has changed");
  const h = (tag, a, ...k) => OE.el(doc, tag, a, ...k);
  const button = (id, text, fn) => { const { label, key } = OE.amp(text); return h("xul:button", { id, label, accesskey: key, command: fn }); };
  const subject = h("div", { id: "oer-subject" }), time = h("div"), place = h("div"), notes = h("textarea", { id: "oer-notes", readonly: true, "aria-label": "Notes", rows: 3 });
  const body = h("div", { id: "oer-body", tabindex: 0, role: "listbox", "aria-multiselectable": true, "aria-label": "Reminders" });
  const menu = h("xul:menupopup", {}); for (const m of TIMES) menu.append(h("xul:menuitem", { label: span(m), value: m }));
  const combo = h("xul:menulist", { id: "oer-time" }, menu), text = OE.amp("&Click Snooze to be reminded again in:");
  const dismissAll = button("oer-all", "Dismiss &All", () => { win.onDismissAllAlarms(); }), dismiss = button("oer-dismiss", "&Dismiss", () => { for (const w of chosen()) if (w.isConnected) w.dismissAlarm(); });
  const snooze = button("oer-snooze", "&Snooze", () => { last = +combo.value; for (const w of chosen()) if (w.isConnected && writable(w)) { const e = new win.Event("snooze", { bubbles: true }); e.detail = last; w.dispatchEvent(e); } });
  const ui = h("div", { id: "oer" },
    h("div", { id: "oer-top" }, h("div", { id: "oer-icon" }), h("div", { id: "oer-text" }, subject, time, place)), notes,
    h("div", { id: "oer-list" }, h("div", { id: "oer-head", "aria-hidden": true }, h("span", {}, "Subject"), h("span", {}, "Date")), body),
    h("div", { class: "oer-row" }, dismissAll, h("div", { class: "oer-gap" }), dismiss),
    h("div", { class: "oer-row" }, h("xul:label", { value: text.label, accesskey: text.key, control: "oer-time" }), h("div", { class: "oer-gap" })), h("div", { class: "oer-row" }, combo, snooze));
  doc.body.append(ui); doc.documentElement.setAttribute("oe-remind", "true"); combo.value = String(last);

  const sel = new Set(); let cur = null, from = null;
  const items = () => [...real.children].filter(w => w.item && w.alarm), chosen = () => items().filter(w => sel.has(w));
  const writable = w => win.cal.acl.isCalendarWritable(w.item.calendar) && win.cal.acl.userCanModifyItem(w.item);
  const show = () => {
    const i = cur?.item; subject.textContent = i ? i.title || "(No subject)" : ""; time.textContent = cur?.querySelector(".alarm-date-label")?.value || (i ? when(win, i) : "");
    place.textContent = ""; const where = i?.getProperty("LOCATION") || "", m = /https?:\/\/[^\s<>"]+/.exec(where);
    if (where) place.append("Location: ", ...(m ? [where.slice(0, m.index), h("a", { href: m[0], click: ev => { ev.preventDefault(); win.launchBrowser(m[0], ev); } }, m[0]), where.slice(m.index + m[0].length)] : [where]));
    notes.value = i?.getProperty("DESCRIPTION") || "";
    const l = chosen(); dismiss.disabled = !l.length; dismissAll.disabled = !items().length; snooze.disabled = combo.disabled = !l.some(writable);
  };
  const paint = () => { for (const r of body.children) { r.classList.toggle("sel", sel.has(r.w)); r.classList.toggle("cur", r.w == cur); r.setAttribute("aria-selected", sel.has(r.w)); if (r.w == cur) { body.setAttribute("aria-activedescendant", r.id); r.scrollIntoView({ block: "nearest" }); } } show(); };
  const draw = () => {
    const l = items(), old = [...body.children].findIndex(r => r.w == cur); for (const w of [...sel]) if (!l.includes(w)) sel.delete(w);
    if (!l.includes(cur)) cur = chosen()[0] || l[Math.min(Math.max(old, 0), l.length - 1)] || null; if (!sel.size && cur) sel.add(cur); if (!l.includes(from)) from = cur;
    body.replaceChildren(...l.map((w, n) => { const r = h("div", { class: "oer-item", role: "option", id: "oer-" + n }, h("span", {}, w.item.title || "(No subject)"), h("span", {}, when(win, w.item))); r.w = w; return r; })); paint();
  };
  const go = (w, ev) => {
    const l = items(); if (!w) return;
    if (ev.shiftKey) { const [a, b] = [l.indexOf(from), l.indexOf(w)].sort((x, y) => x - y); sel.clear(); for (const x of l.slice(Math.max(a, 0), b + 1)) sel.add(x); }
    else if (ev.ctrlKey) { from = w; if (ev.type == "mousedown" || ev.key == " ") { if (!sel.delete(w)) sel.add(w); } }
    else { sel.clear(); sel.add(w); from = w; }
    cur = w; paint();
  };
  body.addEventListener("mousedown", ev => { if (ev.button) return; ev.preventDefault(); body.focus(); go(ev.target.closest(".oer-item")?.w, ev); });
  body.addEventListener("keydown", ev => {
    const l = items(), n = l.indexOf(cur), page = Math.max(1, Math.floor(body.clientHeight / 17) - 1);
    if (ev.ctrlKey && ev.key.toLowerCase() == "a") { for (const w of l) sel.add(w); paint(); ev.preventDefault(); return; }
    const to = { ArrowUp: n - 1, ArrowDown: n + 1, Home: 0, End: l.length - 1, PageUp: n - page, PageDown: n + page, " ": n }[ev.key]; if (to === undefined) return;
    ev.preventDefault(); go(l[Math.min(Math.max(to, 0), l.length - 1)], ev);
  });
  new win.MutationObserver(draw).observe(real, { childList: true }); draw();
  // Thunderbird's size is for its own large rows; a size the user has chosen is kept
  if (win.innerWidth == 600 && win.innerHeight == 300) win.resizeTo(400 + win.outerWidth - 600, 324 + win.outerHeight - 300);
  win.setTimeout(() => body.focus(), 0);                          // not on a button: the window may open while something is being typed
}

export function init(core) {
  OE = core; OE.sheet(URL, "remind.css");
  OE.onDocument(URL, (win, doc) => { win.addEventListener("load", () => { try { build(win, doc); } catch (e) { OE.err("reminder window", e); doc.documentElement.removeAttribute("oe-remind"); doc.getElementById("oer")?.remove(); } }, { capture: true, once: true }); });
}
