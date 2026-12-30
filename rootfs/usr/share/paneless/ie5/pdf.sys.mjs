/* The bar above a PDF page in the shape of 2000 (Acrobat Reader inside Internet Explorer). Firefox's viewer does all the work: every button here
 * presses a button of its own, or is one of its own. Runs only in documents that belong to that viewer (its principal cannot be had by a web page).
 * If anything here fails, the viewer keeps the bar it came with. */
const SHEET = "chrome://paneless-ie5/content/skin/pdf.css", H = "http://www.w3.org/1999/xhtml";
const OWN = [                         // [id, words, viewer's button it presses]
  ["hand", "Hand Tool", "cursorHandTool"], ["select", "Text Select Tool", "cursorSelectTool"],
  ["first", "First Page", "firstPage"], ["last", "Last Page", "lastPage"],
  ["actual", "Actual Size", "page-actual"], ["fit", "Fit in Window", "page-fit"], ["width", "Fit Width", "page-width"],
  ["ccw", "Rotate View CCW", "pageRotateCcw"], ["cw", "Rotate View CW", "pageRotateCw"]];
const TABS = [["Bookmarks", "outlinesViewMenu"], ["Thumbnails", "thumbnailsViewMenu"], ["Attachments", "attachmentsViewMenu"], ["Layers", "layersViewMenu"]];
export class PanelessPdfChild extends JSWindowActorChild {
  handleEvent(ev) {
    const doc = this.document, win = this.contentWindow;
    if (ev.target != doc || doc.nodePrincipal.originNoSuffix != "resource://pdf.js") return;
    try { if (ev.type == "DOMContentLoaded") this.build(doc, win); } catch (e) { doc.documentElement.removeAttribute("paneless"); Services.console.logStringMessage("paneless-ie5: PDF bar: " + e + "\n" + e.stack); }
  }
  build(doc, win) {
    const $ = id => doc.getElementById(id), bar = $("toolbarViewer"), side = $("viewsManager"), scale = $("scaleSelect"), root = doc.documentElement;
    const need = [...OWN.map(o => o[2]).filter(i => !i.startsWith("page-")), ...TABS.map(t => t[1]), "viewsManagerToggleButton", "viewFindButton", "previous", "next", "pageNumber", "numPages", "zoomOutButton", "zoomInButton", "editorModeButtons", "printButton", "downloadButton", "secondaryToolbarToggle", "viewerContainer", "viewsManagerHeader"];
    const gone = need.filter(i => !$(i)); if (!bar || !side || !scale || root.hasAttribute("paneless") || gone.length) throw new Error("the viewer changed: " + gone);
    for (const v of ["page-actual", "page-fit", "page-width"]) if (![...scale.options].some(o => o.value == v)) throw new Error("no " + v);
    win.windowUtils.loadSheetUsingURIString(SHEET, win.windowUtils.USER_SHEET);
    const pairs = [], mk = (tag, cls, id) => { const e = doc.createElementNS(H, tag); if (cls) e.className = cls; if (id) e.id = id; return e; };
    for (const [id, words, of] of OWN) {
      const b = mk("button", "toolbarButton", "m2k-" + id), zoom = of.startsWith("page-"); b.type = "button"; b.title = words; b.setAttribute("aria-label", words);
      b.addEventListener("click", () => { if (zoom) { scale.value = of; scale.dispatchEvent(new win.Event("change", { bubbles: true })); } else $(of).click(); });
      bar.append(b); pairs.push([b, zoom ? null : $(of), of]);
    }
    for (const n of ["a", "b", "c", "d", "e", "f"]) bar.append(mk("div", "m2k-sep", "m2k-sep-" + n));
    const tabs = mk("div", "", "m2k-tabs"); tabs.setAttribute("role", "tablist");
    for (const [words, of] of TABS) { const b = mk("button", "m2k-tab"); b.type = "button"; b.setAttribute("role", "tab"); b.textContent = words; b.addEventListener("click", () => $(of).click()); tabs.append(b); pairs.push([b, $(of), "tab"]); }
    side.prepend(tabs);
    const sync = () => {
      for (const [b, o, k] of pairs) {
        const on = o ? o.classList.contains("toggled") || o.getAttribute("aria-selected") == "true" : scale.value == k;
        if (b.classList.contains("toggled") != on) b.classList.toggle("toggled", on);
        const off = !!o?.disabled; if (b.disabled != off) b.disabled = off;
        const hid = k == "tab" && (o.hidden || o.classList.contains("hidden") || off); if (b.hidden != hid) b.hidden = hid;
      }
    };
    const mo = new win.MutationObserver(sync); for (const [, o] of pairs) if (o) mo.observe(o, { attributes: true, attributeFilter: ["class", "disabled", "hidden", "aria-selected"] });
    // the viewer sets the size in the list without an event: look whenever it writes a new one
    mo.observe(scale, { attributes: true, childList: true, subtree: true, characterData: true }); scale.addEventListener("change", () => win.setTimeout(sync, 0)); $("viewer").addEventListener("wheel", () => win.setTimeout(sync, 300), { passive: true });
    for (const t of ["click", "keyup"]) win.addEventListener(t, () => win.setTimeout(sync, 60));
    root.setAttribute("paneless", "pdf"); sync(); win.setTimeout(sync, 1000);
  }
}
