/* Errors in the scripts of a page, told to the window (more.sys.mjs): the yellow sign in the status bar and the box. Reads only, changes nothing in the page. */
export class PanelessErrorsChild extends JSWindowActorChild {
  handleEvent(e) { if (e.isTrusted && e.target === this.contentWindow && "lineno" in e) this.sendAsyncMessage("error", { line: e.lineno, char: e.colno, text: String(e.message).slice(0, 1000), url: String(e.filename).slice(0, 2000) }); }
}
export class PanelessErrorsParent extends JSWindowActorParent {
  receiveMessage(m) { const d = m.data || {}; Services.obs.notifyObservers({ wrappedJSObject: { bc: this.browsingContext, line: Number(d.line) || 0, char: Number(d.char) || 0, text: String(d.text).slice(0, 1000), url: String(d.url).slice(0, 2000) } }, "paneless-ie5-script-error"); }
}
