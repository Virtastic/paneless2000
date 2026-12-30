"use strict";
/* The Picture, Hyperlink and Paragraph Format boxes of a new message. window.arguments[0] = { win: compose window, OE, el: the picture or link to change } */
const { win, OE, el } = window.arguments[0], $ = id => document.getElementById(id), KIND = document.documentElement.id, ed = win.GetCurrentEditor();
const say = text => { OE.messageBox(window, { text, icon: "warning" }); };
const set = (e, n, v) => { if (el) v === "" ? ed.removeAttribute(e, n) : ed.setAttribute(e, n, v); else if (v !== "") e.setAttribute(n, v); };     // through the editor, so that Undo works
const DO = {
  picture: {
    init() {
      this.src = el?.getAttribute("src") || "";
      $("src").value = this.shown = this.src.startsWith("data:") ? "(" + (/filename=([^;]+)/.exec(this.src) ? decodeURIComponent(RegExp.$1) : "picture") + ")" : this.src;
      for (const [f, a] of [["alt", "alt"], ["border", "border"], ["hspace", "hspace"], ["vspace", "vspace"]]) $(f).value = el?.getAttribute(a) || "";
      $("align").value = el?.getAttribute("align")?.toLowerCase() || "";
      for (const f of ["border", "hspace", "vspace"]) $(f).oninput = () => { $(f).value = $(f).value.replace(/\D/g, ""); };
      $("browse").onclick = () => {
        const fp = Cc["@mozilla.org/filepicker;1"].createInstance(Ci.nsIFilePicker);
        fp.init(window.browsingContext, "Picture", Ci.nsIFilePicker.modeOpen); fp.appendFilter("Graphics Files (*.gif;*.jpg;*.jpeg;*.bmp;*.png)", "*.gif;*.jpg;*.jpeg;*.bmp;*.png"); fp.appendFilters(Ci.nsIFilePicker.filterAll);
        fp.open(r => { if (r == Ci.nsIFilePicker.returnOK) { $("src").value = toWin(fp.file.path); $("src").focus(); } });
      };
    },
    async ok() {
      const v = $("src").value.trim(); let src = v, link = false;
      if (!v) return true;
      if (v == this.shown) src = this.src;
      else if (/^https?:/i.test(v)) link = true;                       // stays a link: it is not fetched and sent with the message
      else {
        const path = toUnix(/^file:/i.test(v) ? Services.io.newURI(v).QueryInterface(Ci.nsIFileURL).file.path : v);
        let bytes, type = "";
        try { type = Cc["@mozilla.org/mime;1"].getService(Ci.nsIMIMEService).getTypeFromExtension(path.split(".").pop()); bytes = await IOUtils.read(path); } catch (e) {}
        if (!bytes || !/^image\//.test(type)) { say(bytes ? `'${v}' is not a picture.` : `The picture '${v}' could not be found.`); $("src").focus(); return false; }
        let s = ""; for (let i = 0; i < bytes.length; i += 32768) s += String.fromCharCode(...bytes.subarray(i, i + 32768));
        src = `data:${type};filename=${encodeURIComponent(path.split("/").pop())};base64,${btoa(s)}`;      // as Thunderbird does: it becomes a part of the message
      }
      const e = el || ed.createElementWithDefaults("img");
      ed.beginTransaction();
      try {
        set(e, "src", src); if (link) set(e, "moz-do-not-send", "true"); else set(e, "moz-do-not-send", "");
        for (const [f, a] of [["alt", "alt"], ["border", "border"], ["hspace", "hspace"], ["vspace", "vspace"], ["align", "align"]]) set(e, a, $(f).value);
        if (!el) ed.insertElementAtSelection(e, true);
      } finally { ed.endTransaction(); }
      return true;
    },
  },
  link: {
    init() {
      const T = [...$("type").options].map(o => o.value), split = u => T.find(t => t != "(other)" && u.toLowerCase().startsWith(t)) || "(other)";
      $("url").value = el?.getAttribute("href") || "http://"; $("type").value = split($("url").value);
      $("url").oninput = () => { $("type").value = split($("url").value); };
      $("type").onchange = () => {
        const t = $("type").value, rest = $("url").value.replace(/^[a-z]+:(\/\/)?/i, "");
        $("url").value = t == "(other)" ? rest : t + (["mailto:", "news:"].includes(t) ? "" : "//") + rest;
      };
    },
    ok() {
      const u = $("url").value.trim();
      if (!u || /^[a-z]+:(\/\/)?$/i.test(u)) return true;
      if (/^\s*(javascript|data|vbscript|chrome|resource|about):/i.test(u)) { say("This type of hyperlink cannot be used in a message."); return false; }
      ed.beginTransaction();
      try {
        if (el) ed.setAttribute(el, "href", u);
        else {
          const a = ed.createElementWithDefaults("a"); a.setAttribute("href", u);
          if (ed.selection.isCollapsed) { a.textContent = u.replace(/^mailto:/i, ""); ed.insertElementAtSelection(a, false); } else ed.insertLinkAroundSelection(a);
        }
      } finally { ed.endTransaction(); }
      return true;
    },
  },
  paragraph: {
    init() {
      const on = (ids, or) => ids.find(i => OE.checked("format." + i, win)) || or;
      this.a = on(["left", "right", "center", "justify"], "left"); this.b = on(["numbers", "bullets"], "none"); $(this.a).checked = $(this.b).checked = true;
    },
    ok() {
      const now = n => document.querySelector(`input[name=${n}]:checked`).id, a = now("a"), b = now("b");
      if (b != this.b) OE.run("format." + (b == "none" ? this.b : b), win);        // the same button switches a list off
      if (a != this.a) OE.run("format." + a, win);
      return true;
    },
  },
}[KIND];
const close_ = () => { window.close(); }, ok = async () => { try { if (await DO.ok()) close_(); } catch (e) { OE.err(KIND, e); close_(); } };
DO.init(); $("ok").onclick = ok; $("no").onclick = close_;
addEventListener("keydown", e => {
  if (e.key == "Escape") close_();
  else if (e.key == "Enter" && document.activeElement?.localName != "button") { e.preventDefault(); ok(); }
  else if (e.altKey && e.key.length == 1) {
    const l = [...document.querySelectorAll("label, button")].find(x => x.querySelector("u")?.textContent.toLowerCase() == e.key.toLowerCase()); if (!l) return;
    e.preventDefault(); const t = l.localName == "button" ? l : l.htmlFor ? $(l.htmlFor) : l.querySelector("input"); t.focus(); if (t != $("url") && t.localName != "select" && t.type != "text") t.click();
  }
});
addEventListener("load", () => {
  try { ChromeUtils.importESModule("chrome://paneless-oe/content/dialogs/caption.sys.mjs").caption(window); } catch (e) {}
  const b = document.body; resizeTo(b.offsetWidth + outerWidth - innerWidth, b.offsetHeight + outerHeight - innerHeight);
  const f = KIND == "paragraph" ? $(DO.a) : $(KIND == "link" ? "url" : "src"); f.focus(); if (KIND == "link") f.setSelectionRange(f.value.length, f.value.length);
});
