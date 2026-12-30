/* Internet Explorer 5 always shows the vertical scroll bar, greyed when the page fits; Firefox shows it only when it is needed.
 * A short page whose <html> and <body> say nothing about scrolling gets "overflow-y: scroll" from a user sheet of this one document:
 * a page's own rule always wins over it, the page cannot see or reach the sheet, and it is not there on paper. Once the page is longer
 * than the window, or locks its scrolling (a box over the page), the sheet goes: the page is on its own again.
 * Frames, pictures, Firefox's own pages (settings, errors, warnings) are left alone. No messages, nothing is read from the page. */
const SHEET = "data:text/css;charset=utf-8," + encodeURIComponent("@media screen { :root { overflow-y: scroll; } }");
export class PanelessScrollChild extends JSWindowActorChild {
  handleEvent(ev) {
    const doc = this.document, win = this.contentWindow;
    if (ev.type == "resize") { if (this.on !== undefined) this.look(); return; }
    if (ev.target != doc || this.on !== undefined || !win || this.browsingContext.parent) return;
    if (!/^(https?|file|data|blob):|^about:blank/.test(doc.documentURI) || doc.nodePrincipal.isSystemPrincipal) return;
    if (doc.contentType != "text/html" || doc.mozSyntheticDocument || !doc.body) return;
    this.on = false; this.look();
    try {
      const again = () => this.look();
      this.mo = new win.MutationObserver(again); for (const e of [doc.documentElement, doc.body]) this.mo.observe(e, { attributes: true, attributeFilter: ["class", "style"] });
      this.ro = new win.ResizeObserver(again); this.ro.observe(doc.documentElement); this.ro.observe(doc.body);
    } catch (e) { this.set(false); }
  }
  look() {
    try {
      const doc = this.document, win = this.contentWindow, root = doc?.documentElement, body = doc?.body; if (!root || !body || !win) return;
      const said = [win.getComputedStyle(root), win.getComputedStyle(body)].map(s => s.overflowX + " " + s.overflowY);
      const free = said[1] == "visible visible" && said[0] == (this.on ? "auto scroll" : "visible visible");
      if (this.never) return;
      const wide = win.scrollMaxX; this.set(free && win.scrollMaxY == 0);
      if (this.on && !wide && win.scrollMaxX) { this.never = true; this.set(false); }      // as wide as the window (100vw): the bar would bring a second one below
    } catch (e) { this.set(false); }
  }
  set(on) {
    if (on == this.on) return;
    try { const u = this.contentWindow.windowUtils; if (on) u.loadSheetUsingURIString(SHEET, u.USER_SHEET); else u.removeSheetUsingURIString(SHEET, u.USER_SHEET); this.on = on; } catch (e) {}
  }
}
