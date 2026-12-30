/* The question a page asks (microphone, camera, place, passwords to keep ...): Firefox's own box, its words, buttons and safeguards. Here is only
 * - that it belongs to its window. On X11 Firefox makes the box a window above every other one, so it lay over Notepad or a second browser window.
 *   PopupNotifications can put its box away without calling it answered (it does so while the window is minimized or an address is typed): it does now
 *   whenever another window is active, and shows it again, with its delay against hasty clicks, when its own window is active again.
 * - that a device chosen in the box is still chosen then
 * - the X of the caption. It is what Esc is to Firefox: no, for now. Nothing lasting is stored: a tick in "Remember" does not count. */
const err = (t, e) => Services.console.logStringMessage("paneless-ie5: " + t + ": " + e + "\n" + (e?.stack || ""));
export function follow(win) {
  const PN = win.PopupNotifications, panel = PN?.panel; if (!panel || PN.paneless || !PN._hidePanel || !PN._shouldSuppress) return; PN.paneless = true;
  const away = () => Services.focus.activeWindow != win, old = PN._shouldSuppress, chosen = new WeakMap();
  PN._shouldSuppress = (...a) => away() || old(...a);
  const lists = () => [...panel.querySelectorAll("menulist")].filter(l => l.id && l.checkVisibility());
  const keep = () => { for (const n of panel.children) if (n.notification) chosen.set(n.notification, new Map(lists().filter(l => n.contains(l)).map(l => [l.id, l.selectedItem?.label]))); };
  const put = () => { for (const n of panel.children) { const m = chosen.get(n.notification); if (!m) continue; chosen.delete(n.notification);
    for (const l of lists()) { const label = n.contains(l) && m.get(l.id), it = label && l.selectedItem?.label != label && [...l.menupopup.children].filter(i => i.label == label && !i.disabled);
      if (it?.length == 1) { l.selectedItem = it[0]; it[0].dispatchEvent(new win.CustomEvent("command", { bubbles: true })); } } } };
  win.addEventListener("deactivate", () => win.setTimeout(() => {
    if (win.closed || !away() || !PN.isPanelOpen) return;
    try { keep(); PN._suppress = true; PN._hidePanel().catch(e => err("question", e)); } catch (e) { err("question", e); }
  }, 0), true);
  panel.addEventListener("popupshown", ev => { if (ev.target == panel) try { put(); } catch (e) { err("question", e); } });
  // Firefox shows no X where the page waits for an answer; ours is always there (window.css) and says what Esc says
  panel.addEventListener("command", ev => {
    const x = ev.target.closest?.(".popup-notification-closebutton"), el = x?.closest("popupnotification"), n = el?.notification; if (!n || !n.options.hideClose) return;
    ev.stopPropagation(); ev.preventDefault(); 
    if (n.id == "web-notifications") return void PN.remove(n, true);                // here Esc is "Always Block": closing the box refuses this one time, nothing is stored
    if (el.checkbox) el.checkbox.checked = false; PN._onButtonEvent(ev, n.options.escAction, "esc-press", el);
  }, true);
}
