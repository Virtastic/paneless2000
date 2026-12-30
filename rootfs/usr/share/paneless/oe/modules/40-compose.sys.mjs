/* PANELESS Outlook Express: the New Message window (messengercompose.xhtml). Thunderbird keeps doing the work: its address
 * fields, editor, attachment list, drafts and sending; this file only puts Outlook Express's frame and wording around them. */
import { ctx } from "chrome://paneless-oe/content/oe-ctx.sys.mjs";
import { UI } from "chrome://paneless-oe/content/oe-ui.sys.mjs";

const COMP = "chrome://messenger/content/messengercompose/messengercompose.xhtml";
const COLORS = ["Black", "Maroon", "Green", "Olive", "Navy", "Purple", "Teal", "Gray", "Silver", "Red", "Lime", "Yellow", "Blue", "Fuchsia", "Aqua", "White"];
const SIZES = [8, 10, 12, 14, 18, 24, 36];
const STYLES = [["Normal", ""], ["Formatted", "pre"], ["Address", "address"], ["Heading 1", "h1"], ["Heading 2", "h2"], ["Heading 3", "h3"], ["Heading 4", "h4"], ["Heading 5", "h5"], ["Heading 6", "h6"], ["Paragraph", "p"]];

export function init(OE) {
  const { S } = OE, pref = Services.prefs, T = Ci.nsIMsgCompType;
  OE.sheet(COMP, "frame.css"); OE.sheet(COMP, "compose.css");
  const isC = win => ctx(win).kind == "compose";
  const reg = (id, fn, en, o) => OE.registerCommand(id, fn, en ? w => isC(w) && en(w) : isC, o);
  const ctl = cmd => win => { const c = win.document.commandDispatcher.getControllerForCommand(cmd) || win.controllers?.getControllerForCommand?.(cmd); return !!c && c.isCommandEnabled(cmd); };
  const tb = (id, cmd, o) => reg(id, win => win.goDoCommand(cmd), ctl(cmd), o);
  const rich = win => !!win.gMsgCompose?.composeHTML && !win.oePlainText;
  const state = (win, id) => win.document.getElementById(id)?.getAttribute("state") || "";
  const body = win => win.GetCurrentEditor?.()?.document;

  // ---- file, send
  const recipients = win => ["toAddr", "ccAddr", "bccAddr", "newsgroupsAddr"].some(n => { const r = win.document.getElementById(n + "Container"); return r && (r.querySelector("mail-address-pill") || r.querySelector("input")?.value.trim()); });
  const sendable = win => {
    if (!OE.needAccount(win)) return false;
    if (!recipients(win)) { OE.messageBox(win, { text: "You must specify some recipients for the message.", icon: "warning" }); return false; }
    return true;
  };
  reg("compose.send", async win => { if (sendable(win)) { await win.pillifyRecipients?.(); win.goDoCommand("cmd_sendNow"); } }, win => !win.gSendOperationInProgress);
  reg("compose.sendlater", async win => { if (sendable(win)) { await win.pillifyRecipients?.(); win.goDoCommand("cmd_sendLater"); } }, win => !win.gSendOperationInProgress);
  reg("compose.save", win => { win.oeSaved = true; win.goDoCommand("cmd_saveAsDraft"); });
  const both = (id, fn, en, o) => {                             // these ids exist for the main window too
    const old = { fn: (w, a) => OE.has(id + "~") && OE.run(id + "~", w, a), en: w => OE.has(id + "~") && OE.enabled(id + "~", w) };
    if (OE.has(id)) OE.alias(id + "~", id);
    OE.registerCommand(id, (w, a) => (isC(w) ? fn(w, a) : old.fn(w, a)), w => (isC(w) ? !en || en(w) : old.en(w)), o);
  };
  both("message.saveas", win => win.goDoCommand("cmd_saveAsFile"));
  both("message.print", win => win.goDoCommand("cmd_print"));
  both("window.close", win => win.goDoCommand("cmd_close"));
  both("message.saveattachments", () => {}, () => false);
  both("message.moveto", () => {}, () => false); both("message.copyto", () => {}, () => false);

  // ---- insert
  tb("insert.attachment", "cmd_attachFile");
  tb("insert.card", "cmd_attachVCard", { checked: win => !!win.gMsgCompose?.compFields?.attachVCard });
  reg("insert.line", win => win.GetCurrentEditor().insertHTML("<hr>"), rich);
  // Picture, Hyperlink, Paragraph Format: our boxes (win/insert.js); Thunderbird's own if one cannot be opened
  const box = (win, page, tag, cmd) => {
    try {
      const ed = win.GetCurrentEditor(), el = tag ? ed.getSelectedElement(tag) : null;
      win.openDialog(OE.BASE + "win/" + page + ".xhtml", "_blank", "chrome,titlebar,dialog=yes,modal=yes,centerscreen,resizable=no", { win, OE, el });
    } catch (e) { OE.err(page, e); if (cmd) win.goDoCommand(cmd); }
    win.GetCurrentEditorElement?.()?.focus();
  };
  reg("insert.picture", win => box(win, "picture", "img", "cmd_image"), rich);
  reg("compose.link", win => box(win, "link", "href", "cmd_link"), rich);
  reg("format.paragraph", win => box(win, "paragraph"), rich);
  reg("compose.unlink", win => win.goDoCommand("cmd_removeLinks"), win => rich(win) && ctl("cmd_removeLinks")(win));
  reg("insert.textfile", win => {
    const fp = Cc["@mozilla.org/filepicker;1"].createInstance(Ci.nsIFilePicker);
    fp.init(win.browsingContext, "Insert Text File", Ci.nsIFilePicker.modeOpen);
    fp.appendFilter("Text Files (*.txt)", "*.txt"); fp.appendFilter("HTML Files (*.htm;*.html)", "*.htm;*.html"); fp.appendFilters(Ci.nsIFilePicker.filterAll);
    fp.open(async r => {
      if (r != Ci.nsIFilePicker.returnOK) return;
      const bytes = await win.IOUtils.read(fp.file.path, { maxBytes: 4194304 });
      let text; try { text = new TextDecoder("utf-8", { fatal: true }).decode(bytes); } catch (e) { text = new TextDecoder("windows-1252").decode(bytes); }
      if (/\.html?$/i.test(fp.file.leafName) && rich(win)) text = new win.DOMParser().parseFromString(text, "text/html").body.innerText;   // the words only: nothing active
      win.GetCurrentEditor().QueryInterface(Ci.nsIEditorMailSupport).insertTextWithQuotations(text);
    });
  });
  const signature = win => { const i = win.gCurrentIdentity; return i && !i.attachSignature ? i.htmlSigText || "" : ""; };
  UI.registerDyn("signature", win => [{ l: "Signature #&1", off: !signature(win), fn: w => { const i = w.gCurrentIdentity, t = signature(w); i.htmlSigFormat && rich(w) ? w.GetCurrentEditor().insertHTML(t) : w.GetCurrentEditor().insertText(t); } }]);

  // ---- format
  const doc1 = (win, cmd) => { win.goDoCommand(cmd); };
  for (const [id, cmd] of [["format.bold", "cmd_bold"], ["format.italic", "cmd_italic"], ["format.underline", "cmd_underline"], ["format.numbers", "cmd_ol"], ["format.bullets", "cmd_ul"]])
    reg(id, win => { doc1(win, cmd); }, rich, { checked: win => rich(win) && state(win, cmd) == "true" });
  reg("format.indent", win => win.goDoCommand("cmd_indent"), rich); reg("format.outdent", win => win.goDoCommand("cmd_outdent"), rich);
  for (const a of ["left", "center", "right", "justify"])
    reg("format." + a, win => win.doStatefulCommand("cmd_align", a), rich, { checked: win => rich(win) && (state(win, "cmd_align") || "left") == a });
  const font = win => { const f = state(win, "cmd_fontFace"); return f == "mixed" ? "" : !f ? pref.getStringPref("msgcompose.font_face", "Arial") : f.split(",")[0].replace(/["']/g, "").trim(); };
  const setFont = (win, f) => { win.doStatefulCommand("cmd_fontFace", f); win.focusMsgBody?.(); };
  const size = win => { let c = ""; try { c = win.GetCurrentEditor() ? win.getLegacyFontSize() : ""; } catch (e) {} const n = parseInt(c) || { "x-small": 1, small: 2, medium: 3, large: 4, "x-large": 5, "xx-large": 6 }[pref.getStringPref("msgcompose.font_size", "small")] || 2; return String(SIZES[n - 1] || 10); };
  const setSize = (win, n) => { win.EditorSetFontSize(String(n)); win.focusMsgBody?.(); };
  const setColor = (win, c) => { win.doStatefulCommand("cmd_fontColor", c); win.focusMsgBody?.(); };
  const hex = { Black: "#000000", Maroon: "#800000", Green: "#008000", Olive: "#808000", Navy: "#000080", Purple: "#800080", Teal: "#008080", Gray: "#808080", Silver: "#c0c0c0", Red: "#ff0000", Lime: "#00ff00", Yellow: "#ffff00", Blue: "#0000ff", Fuchsia: "#ff00ff", Aqua: "#00ffff", White: "#ffffff" };
  const swatch = c => OE.BASE + "skin/ctl/color-" + c.toLowerCase() + ".svg";
  const colors = () => [{ l: "&Automatic", fn: w => setColor(w, "") }, 0, ...COLORS.map(c => ({ l: c, icon: swatch(c), fn: w => setColor(w, hex[c]) }))];
  UI.registerDyn("style", win => STYLES.map(([l, v]) => ({ l, r: 1, on: (state(win, "cmd_paragraphState") || "") == v, off: !rich(win), fn: w => { w.doStatefulCommand("cmd_paragraphState", v || "x-" && v); w.focusMsgBody?.(); } }))
    .concat([{ l: "Numbered List", off: !rich(win), fn: w => w.goDoCommand("cmd_ol") }, { l: "Bulleted List", off: !rich(win), fn: w => w.goDoCommand("cmd_ul") }]));
  UI.registerDyn("bgcolor", win => COLORS.map(c => ({ l: c, icon: swatch(c), off: !rich(win), fn: w => w.GetCurrentEditor().setAttribute(body(w).body, "bgcolor", hex[c]) })));
  UI.registerDyn("encoding", () => [{ l: "Unicode (UTF-8)", r: 1, on: true, fn() {} }]);
  UI.registerDyn("stationeryapply", () => []);
  reg("format.html", win => { win.oePlainText = false; win.gMsgCompose.compFields.deliveryFormat = Ci.nsIMsgCompSendFormat.Unset; win.oeBars(); }, win => !!win.gMsgCompose?.composeHTML, { checked: rich });
  reg("format.plain", win => {
    if (!rich(win)) return;
    if (OE.messageBox(win, { text: "Warning: By changing the formatting of this message from HTML to plain text, you will lose any current formatting in the message.\n\nSelect OK to continue.", icon: "warning", buttons: ["OK", "Cancel"] }) != 0) return;
    const ed = win.GetCurrentEditor(); ed.beginTransaction();
    try { ed.selectAll(); ed.removeAllInlineProperties(); ed.selection.collapseToStart(); } finally { ed.endTransaction(); }
    win.oePlainText = true; win.gMsgCompose.compFields.deliveryFormat = Ci.nsIMsgCompSendFormat.PlainText; win.oeBars();
  }, win => !!win.gMsgCompose, { checked: win => !rich(win) });
  reg("compose.sendpictures", () => {}, () => false, { checked: () => true });
  reg("compose.sourceedit", () => {}, () => false);
  reg("compose.background", win => win.goDoCommand("cmd_pageProperties"), () => false);
  if (!OE.has("format.font")) reg("format.font", () => {}, () => false);

  // ---- tools
  reg("compose.spelling", win => win.goDoCommand("cmd_spelling"));
  reg("compose.checknames", async win => { await win.pillifyRecipients?.(); if (win.document.querySelector("mail-address-pill.invalid-address")) OE.messageBox(win, { text: "Some of the recipients for this message are not valid. Please verify the names.", icon: "warning" }); });
  reg("compose.readreceipt", win => win.ToggleReturnReceipt(), null, { checked: win => !!win.gMsgCompose?.compFields?.returnReceipt });
  reg("compose.newsgroups", () => {}, () => false);
  const canSign = win => (win.isSmimeSigningConfigured?.() || win.isPgpConfigured?.()), canEnc = win => (win.isSmimeEncryptionConfigured?.() || win.isPgpConfigured?.());
  reg("security.sign", win => { if (canSign(win)) win.toggleGlobalSignMessage(); else OE.messageBox(win, { text: "You cannot send digitally signed messages because you do not have any digital IDs.", icon: "warning" }); }, null, { checked: win => !!win.gSendSigned });
  reg("security.encrypt", win => { if (canEnc(win)) win.toggleEncryptMessage(); else OE.messageBox(win, { text: "You cannot encrypt this message because the digital ID(s) for one or more recipients is missing.", icon: "warning" }); }, null, { checked: win => !!win.gSendEncrypted });
  for (const p of ["High", "Normal", "Low"])
    reg("priority." + p.toLowerCase(), win => { win.PriorityMenuSelect({ getAttribute: () => p }); win.gContentChanged = true; win.oeHeaders(); }, win => !!win.gMsgCompose, { checked: win => (win.gMsgCompose?.compFields?.priority || "Normal") == p });
  both("contact.addall", () => {});

  // ---- window
  OE.onEarly(COMP, (win, doc) => {
    doc.documentElement.setAttribute("icon", "oecompose");           // chrome/icons/default/oecompose*.png
    if (Services.xulStore.hasValue(COMP, doc.documentElement.id, "width")) return;
    doc.documentElement.setAttribute("width", Math.min(win.screen.availWidth - 20, 640)); doc.documentElement.setAttribute("height", Math.min(win.screen.availHeight - 40, 480));
  });

  OE.onDocument(COMP, (win, doc) => {
    const $ = id => doc.getElementById(id), el = (t, a, ...k) => OE.el(doc, t, a, ...k);
    doc.documentElement.setAttribute("paneless-oe", "compose");
    const box = $("compose-toolbox"), bar = $("compose-toolbar-menubar2"), mb = bar.querySelector("menubar");
    bar.setAttribute("autohide", "false"); bar.removeAttribute("inactive"); bar.classList.add("oe-band");
    bar.prepend(el("div", { class: "oe-grip" })); bar.append(el("div", { class: "oe-flag" }));
    UI.menubar(OE, win, mb, UI.MENUS.compose);
    const tbar = el("div", { id: "oe-toolbar", class: "oe-band", style: "--bw:50px" }), end = el("div", { class: "oe-band-end" });
    box.after(tbar, end);
    UI.toolbar(OE, win, tbar, [
      { c: "compose.send", n: 47, l: "Send", tip: "Send Message" }, 0,
      { c: "edit.cut", n: 43, l: "Cut", tip: "Cut" }, { c: "edit.copy", n: 44, l: "Copy", tip: "Copy" }, { c: "edit.paste", n: 45, l: "Paste", tip: "Paste" }, { c: "edit.undo", n: 46, l: "Undo", tip: "Undo" }, 0,
      { c: "compose.checknames", n: 48, l: "Check", tip: "Check Names" }, { c: "compose.spelling", n: 59, l: "Spelling", tip: "Spelling" }, 0,
      { c: "insert.attachment", n: 49, l: "Attach", tip: "Insert File" }, { c: "priority.high", n: 56, l: "Priority", tip: "Set Priority", drop: "priorityDrop", onlyDrop: true, nopress: true }, 0,
      { c: "security.sign", n: 60, l: "Sign", tip: "Digitally sign message" }, { c: "security.encrypt", n: 55, l: "Encrypt", tip: "Encrypt message" }, { c: "app.offline", n: 41, l: "Offline", tip: "Work Offline", nopress: true },
    ]);

    // ---- address rows: the label is a button with the address book icon, as in Outlook Express
    const NAMES = { To: ["To", "&To:"], Cc: ["Cc", "&Cc:"], Bcc: ["Bcc", "&Bcc:"], Reply: ["Reply", "Reply-To:"], Newsgroups: ["Newsgroups", "Newsgroups:"], Followup: ["Followup", "Followup-To:"] };
    for (const [n, [row, text]] of Object.entries(NAMES)) {
      const r = $("addressRow" + row), host = r?.querySelector(".address-label-container");
      if (!host) continue;
      const { label } = OE.amp(text), book = ["To", "Cc", "Bcc"].includes(n);
      const b = el("div", { class: "oe-to" + (book ? " book" : ""), title: { To: "Select recipients from a list", Cc: "Select carbon copy recipients from a list", Bcc: "Select blind carbon copy recipients from a list" }[n] || null }, book ? el("i", {}) : null, el("span", {}, label));
      if (book) b.addEventListener("click", () => OE.run("compose.recipients", win, { field: n.toLowerCase() }));
      host.append(b);
    }
    $("subjectLabel-box")?.append(el("div", { class: "oe-to" }, el("span", {}, "Subject:")));
    $("identityLabel-box")?.append(el("div", { class: "oe-to" }, el("span", {}, "From:")));
    // From: a drop-down list of the accounts, shown only when there are several
    const idOf = i => { const acc = S.MailServices.accounts.accounts.find(a => a.identities.some(x => x.key == i.key)); return i.email + "    (" + (acc?.incomingServer?.prettyName || i.identityName) + ")"; };
    const from = UI.combo(OE, win, $("top-gradient-box") || doc.body, { id: "oe-fromlist", width: 0, tip: null, value: () => { const i = win.gCurrentIdentity || win.gMsgCompose?.identity; return i ? idOf(i) : ""; },
      items: () => S.MailServices.accounts.allIdentities.map(i => ({ l: idOf(i), v: i.key })),
      set: k => { const m = $("msgIdentity"), it = m.getElementsByAttribute("identitykey", k)[0]; if (it) { m.selectedItem = it; win.LoadIdentity(false); } } });
    const info = el("div", { id: "oe-info" }), att = el("div", { id: "oe-attach", hidden: "hidden" }, el("div", { class: "oe-to" }, el("span", {}, "Attach:")), el("div", { class: "field atts", tabindex: "0" }));
    $("MsgHeadersToolbar").prepend(info); $("subject-box").after(att);

    const headers = win.oeHeaders = () => {
      if (OE.plain || win.closed) return;
      const all = pref.getBoolPref("paneless.oe.compose.allheaders", false), ids = S.MailServices.accounts.allIdentities.length;
      $("addressRowCc")?.classList.remove("hidden");
      const bcc = $("addressRowBcc");
      if (bcc && all) bcc.classList.remove("hidden");
      doc.documentElement.toggleAttribute("oe-from", ids > 1);
      const p = win.gMsgCompose?.compFields?.priority;
      info.replaceChildren(...(p == "High" || p == "Highest" ? [el("div", {}, el("i", { class: "high" }), "This message is High Priority.")] : p == "Low" || p == "Lowest" ? [el("div", {}, el("i", { class: "low" }), "This message is Low Priority.")] : []));
    };

    // ---- formatting bar
    const fbar = el("div", { id: "oe-format" });
    ($("FormatToolbox") || $("messageArea")).before(fbar);
    let fonts = null;
    const face = UI.combo(OE, win, fbar, { id: "oe-font", width: 158, tip: "Font", value: () => font(win), set: f => setFont(win, f), rows: 14,
      items: () => (fonts ??= [...new Set(Cc["@mozilla.org/gfx/fontenumerator;1"].getService(Ci.nsIFontEnumerator).EnumerateAllFonts())].filter(f => !/^(PANELESS|\.|Noto|KaTeX|(serif|sans-serif|monospace|math|cursive|fantasy|emoji|system-ui|ui-.*)$)/.test(f)).map(f => ({ l: f, v: f }))) });
    const sz = UI.combo(OE, win, fbar, { id: "oe-size", width: 44, tip: "Font Size", value: () => size(win), set: v => setSize(win, v), items: () => SIZES.map((s, i) => ({ l: String(s), v: i + 1 })) });
    const fmt = el("div", { class: "oe-small" }); fbar.append(fmt);
    UI.toolbar(OE, win, fmt, [
      { c: "format.style", n: 0, tip: "Paragraph Style", drop: win => UI.dynItems("style", win), onlyDrop: true }, 0,
      { c: "format.bold", n: 1, tip: "Bold" }, { c: "format.italic", n: 2, tip: "Italic" }, { c: "format.underline", n: 3, tip: "Underline" }, { c: "format.color", n: 4, tip: "Font Color", drop: colors, onlyDrop: true }, 0,
      { c: "format.numbers", n: 5, tip: "Formatting Numbers" }, { c: "format.bullets", n: 6, tip: "Formatting Bullets" }, { c: "format.outdent", n: 7, tip: "Decrease Indentation" }, { c: "format.indent", n: 8, tip: "Increase Indentation" }, 0,
      { c: "format.left", n: 9, tip: "Align Left" }, { c: "format.center", n: 10, tip: "Center" }, { c: "format.right", n: 11, tip: "Align Right" }, { c: "format.justify", n: 12, tip: "Justify" }, 0,
      { c: "insert.line", n: 13, tip: "Insert Horizontal Line" }, { c: "compose.link", n: 14, tip: "Create a Hyperlink" }, { c: "insert.picture", n: 15, tip: "Insert Picture" },
    ], false);
    const status = el("div", { id: "oe-status" });
    $("status-bar").after(status);
    UI.statusbar(OE, win, status, [{ id: "oe-count", flex: "1 1 0" }]);
    UI.cues(OE, win);
    // Tab: To, Cc, Bcc, Subject, text. Thunderbird stays in the field to show the recipient it made.
    win.addEventListener("keydown", e => {
      if (OE.plain || e.key != "Tab" || e.ctrlKey || e.altKey || e.metaKey) return;
      const at = e.composedTarget?.closest ? e.composedTarget : doc.activeElement, inp = at?.closest?.(".address-row")?.querySelector(".address-row-input");
      if (!inp && at?.id != "msgSubject" && doc.activeElement?.id != "msgSubject") return;
      const list = [...doc.querySelectorAll("#MsgHeadersToolbar .address-row:not(.hidden) .address-row-input")].filter(x => x.getBoundingClientRect().width > 0);
      list.push(doc.getElementById("msgSubject"));
      let i = inp ? list.indexOf(inp) : list.length - 1;
      if (i < 0 || (e.shiftKey && i == 0)) return;
      if (inp) { try { inp.popup?.closePopup?.(); win.recipientAddPills(inp); } catch (x) { return; } }
      e.preventDefault(); e.stopImmediatePropagation();
      i += e.shiftKey ? -1 : 1;
      if (i < list.length) list[i].focus(); else win.focusMsgBody();
    }, true);
    UI.keys(OE, win, UI.KEYS.compose, ["composeKeys", "editorKeys"]);

    win.oeBars = () => {
      tbar.hidden = end.hidden = !pref.getBoolPref("paneless.oe.compose.toolbar", true);
      fbar.hidden = !rich(win) || !pref.getBoolPref("paneless.oe.compose.formatbar", true);
      status.hidden = !pref.getBoolPref("paneless.oe.compose.status", true);
      UI.refresh(win);
    };
    UI.onRefresh(win, () => { from.oeUpdate(); face.oeUpdate(); sz.oeUpdate(); });

    // Insert Attachment (msoeres strings 4456 and 4455): Thunderbird's own steps with the title and the button of the original
    if (["AttachFile", "FileToAttachment", "AddAttachments", "GetLastAttachDirectory", "SetLastAttachDirectory"].every(f => typeof win[f] == "function")) {
      const old = win.AttachFile;
      win.AttachFile = function () {
        if (OE.plain) return old.apply(this, arguments);
        const fp = Cc["@mozilla.org/filepicker;1"].createInstance(Ci.nsIFilePicker);
        fp.init(win.browsingContext, "Insert Attachment", Ci.nsIFilePicker.modeOpenMultiple);
        fp.okButtonLabel = "_Attach";
        const dir = win.GetLastAttachDirectory(); if (dir) fp.displayDirectory = dir;
        fp.appendFilters(Ci.nsIFilePicker.filterAll);
        fp.open(rv => {
          const files = rv == Ci.nsIFilePicker.returnOK && fp.files ? [...fp.files] : [];
          if (files.length) { win.AddAttachments(files.map(f => win.FileToAttachment(f))); win.SetLastAttachDirectory(files.at(-1)); }
        });
      };
    }
    // ---- attachments: a line under the subject, drawn from Thunderbird's own list
    const bucket = $("attachmentBucket"), field = att.lastChild;
    const attach = () => {
      const items = [...bucket.querySelectorAll("richlistitem")];
      att.hidden = !items.length;
      field.replaceChildren(...items.map(it => {
        const a = it.attachment || {}, name = a.name || it.getAttribute("name") || "", n = Number(a.size) > 0 ? a.size : 0;
        const e = el("span", { class: "att" + (it.selected ? " selected" : "") }, el("img", { src: OE.attachIcon({ name, contentType: a.contentType }), width: 16, height: 16, alt: "" }), el("span", {}, OE.attachLabel({ name, size: n })));
        const sel = () => { bucket.clearSelection(); bucket.addItemToSelection(it); for (const o of field.children) o.classList.toggle("selected", o == e); };
        e.addEventListener("mousedown", sel);
        e.addEventListener("dblclick", () => win.OpenSelectedAttachment());
        e.addEventListener("contextmenu", ev => { ev.preventDefault(); sel(); UI.open(OE, win, [{ l: "&Open", fn: () => win.OpenSelectedAttachment() }, 0, { l: "A&dd...", c: "insert.attachment" }, { l: "&Remove", fn: () => win.RemoveSelectedAttachment() }], ev); });
        return e;
      }));
    };
    field.addEventListener("keydown", e => { if (e.key == "Delete" && field.querySelector(".selected")) { e.preventDefault(); win.RemoveSelectedAttachment(); } });
    new win.MutationObserver(attach).observe(bucket, { childList: true, subtree: true, attributes: true, attributeFilter: ["name", "size", "label"] });
    // ---- the state of the formatting commands
    const cmds = $("editorCommands") || doc;
    new win.MutationObserver(() => UI.refresh(win)).observe(doc.querySelector("#cmd_bold")?.parentNode || cmds, { subtree: true, attributes: true, attributeFilter: ["state", "disabled"] });

    win.addEventListener("load", () => {
      // the title is the subject, or "New Message"
      win.SetComposeWindowTitle = () => { doc.title = $("msgSubject").value.trim() || "New Message"; };
      const sl = win.stateListener;
      if (sl) for (const f of ["NotifyComposeBodyReady"]) {
        const old = sl[f];
        sl[f] = function (...a) { const r = old.apply(this, a); try { quote(win); win.SetComposeWindowTitle(); headers(); win.oeBars(); } catch (e) { OE.err("quote", e); } return r; };
      }
      // Send: the message is saved in the Outbox first and sent from there, so a failed transfer never loses it.
      // (Thunderbird's own background sending only watches an Outbox that existed when the program was started.)
      if (typeof win.SendMessage == "function" && typeof win.SendMessageLater == "function" && sl?.ComposeProcessDone) {
        const old = win.SendMessage, done = sl.ComposeProcessDone;
        win.SendMessage = function (...a) {
          if (OE.plain) return old.apply(this, a);
          win.oeFlush = pref.getBoolPref("paneless.oe.sendNow", true) && !Services.io.offline;
          return win.SendMessageLater();
        };
        sl.ComposeProcessDone = function (code) {
          const flush = win.oeFlush && Components.isSuccessCode(code); win.oeFlush = false;
          const r = done.apply(this, arguments);
          if (flush) OE.flushOutbox?.();
          return r;
        };
      }
      headers(); win.oeBars(); win.SetComposeWindowTitle();
    }, { once: true });
    $("msgSubject").addEventListener("input", () => win.setTimeout(() => win.SetComposeWindowTitle(), 0));
    for (const ev of ["compose-window-init", "compose-editor-ready", "compose-from-changed", "keyup", "mouseup", "focus"]) win.addEventListener(ev, () => { if (ev.startsWith("compose")) headers(); UI.refresh(win); }, true);
    doc.addEventListener("commandupdate", () => UI.refresh(win), true);

    // right-click in the text: the menu of inetres.dll
    let at = null;
    win.addEventListener("contextmenu", e => { at = { target: doc.documentElement, screenX: e.screenX, screenY: e.screenY }; }, true);
    win.addEventListener("popupshowing", e => {
      if (OE.plain || e.target.id != "msgComposeContext" || !at) return;
      e.preventDefault(); e.stopImmediatePropagation();
      const where = at;
      win.setTimeout(() => UI.open(OE, win, [{ l: "Cu&t", c: "edit.cut" }, { l: "&Copy", c: "edit.copy" }, { l: "&Paste", c: "edit.paste" }, 0, { l: "Select &All", c: "edit.selectall" }, ...(win.gMsgCompose?.composeHTML && !win.oePlainText
        ? [0, { l: "&Font...", c: "format.font" }, { l: "Para&graph...", c: "format.paragraph" }, 0, { l: "&Increase Indent", c: "format.indent" }, { l: "&Decrease Indent", c: "format.outdent" }] : []), 0, { l: "Pr&operties", off: true }], where), 0);
    }, true);

    // "The message has been saved in your 'Drafts' folder."
    win.addEventListener("aftersave", () => {
      if (!win.oeSaved) return;
      win.oeSaved = false;
      const o = { text: "The message has been saved in your 'Drafts' folder.", icon: "info", check: "&Don't show me this again." };
      if (pref.getBoolPref("paneless.oe.hideSavedNote", false)) return;
      // after Thunderbird has unlocked the window again: a modal box opened before that sends the window behind the main one
      win.setTimeout(() => { if (win.closed) return; OE.messageBox(win, o); if (o.checked) pref.setBoolPref("paneless.oe.hideSavedNote", true); }, 100);
    });
    /** For the Select Recipients dialog (oedialogs). */
    win.OEaddRecipients = o => { for (const [k, row] of [["to", "addressRowTo"], ["cc", "addressRowCc"], ["bcc", "addressRowBcc"]]) if (o[k]?.length) { const r = $(row); r.classList.remove("hidden"); win.addressRowAddRecipientsArray(r, o[k]); } };
    win.OEgetRecipients = () => Object.fromEntries([["to", "addressRowTo"], ["cc", "addressRowCc"], ["bcc", "addressRowBcc"]].map(([k, row]) => [k, [...$(row).querySelectorAll("mail-address-pill")].map(p => p.fullAddress)]));
    OE.onPlain(() => { for (const e of [tbar, end, fbar, status, info, att, ...doc.querySelectorAll(".oe-grip, .oe-flag, .oe-to, .oe-combo-pop")]) e?.remove(); bar.classList.remove("oe-band"); });
  });
  OE.registerCommand("format.style", () => {}, rich); OE.registerCommand("format.color", () => {}, rich);
  OE.registerCommand("view.formatbar", win => { pref.setBoolPref("paneless.oe.compose.formatbar", !pref.getBoolPref("paneless.oe.compose.formatbar", true)); win.oeBars(); }, rich, { checked: () => pref.getBoolPref("paneless.oe.compose.formatbar", true) });

  // ---- "----- Original Message -----"
  const orig = win => { const u = win.gMsgCompose?.originalMsgURI; if (!u) return null; try { return S.MailServices.messageServiceFromURI(u).messageURIToMsgHdr(u); } catch (e) { return null; } };
  const sent = h => { const d = new Date(h.date / 1000); return d.toLocaleDateString("en-US", { weekday: "long", month: "long", day: "2-digit", year: "numeric" }) + " " + d.toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit" }); };
  const people = v => S.MailServices.headerParser.parseDecodedHeader(v || "").filter(a => a.email).map(a => ({ name: a.name || a.email, email: a.email }));
  function quote(win) {
    const type = win.gComposeType, fwd = type == T.ForwardInline, reply = [T.Reply, T.ReplyAll, T.ReplyToSender, T.ReplyToGroup, T.ReplyToSenderAndGroup, T.ReplyToList].includes(type);
    if ((!fwd && !reply) || win.oeQuoted) return;
    const h = orig(win), ed = win.GetCurrentEditor(), d = ed?.document;
    if (!h || !d?.body) return;
    win.oeQuoted = true;
    // Outlook Express writes the quoted text in the colour of the message, not in blue
    try { d.defaultView.windowUtils.loadSheetUsingURIString("data:text/css,span[_moz_quote]{color:inherit !important}", Ci.nsIDOMWindowUtils.USER_SHEET); } catch (e) {}
    const from = people(h.mime2DecodedAuthor), to = people(h.mime2DecodedRecipients), cc = people(h.ccList), subj = (h.flags & Ci.nsMsgMessageFlags.HasRe && !/^re:/i.test(h.mime2DecodedSubject) ? "Re: " : "") + h.mime2DecodedSubject;
    ed.enableUndo(false);
    try {
      if (win.gMsgCompose.composeHTML) {
        const S10 = "font: 10pt arial", div = (s, ...k) => { const e = d.createElement("div"); if (s) e.setAttribute("style", s); e.append(...k); return e; }, b = t => { const e = d.createElement("b"); e.textContent = t; return e; };
        const links = l => l.flatMap((p, i) => { const a = d.createElement("a"); a.setAttribute("title", p.email); a.setAttribute("href", "mailto:" + p.email); a.textContent = p.name; return i ? [" ; ", a] : [a]; });
        const head = [div(S10, "----- Original Message ----- "), div("background: #e4e4e4; font: 10pt arial; color: black", b("From:"), " ", ...links(from)), div(S10, b("To:"), " ", ...links(to)), ...(cc.length ? [div(S10, b("Cc:"), " ", ...links(cc))] : []), div(S10, b("Sent:"), " " + sent(h)), div(S10, b("Subject:"), " " + subj), div("", d.createElement("br"))];
        if (reply) {
          const q = d.querySelector('blockquote[type="cite"]');
          d.querySelector(".moz-cite-prefix")?.remove();
          if (q) { q.setAttribute("style", "padding-right: 0px; padding-left: 5px; margin-left: 5px; border-left: #000000 2px solid; margin-right: 0px"); q.prepend(...head); }
        } else {
          const c = d.querySelector(".moz-forward-container");
          const tbl = c?.querySelector(".moz-email-headers-table");
          if (tbl) { while (c.firstChild && c.firstChild != tbl) c.firstChild.remove(); while (tbl.nextSibling && (tbl.nextSibling.nodeName == "BR" || (tbl.nextSibling.nodeType == 3 && !tbl.nextSibling.data.trim()))) tbl.nextSibling.remove(); tbl.remove(); c.prepend(...head); if (c.previousSibling?.nodeName != "BR") c.before(d.createElement("br")); }
        }
      } else if (reply) {
        const addr = l => l.map(p => (p.name != p.email ? `"${p.name}" <${p.email}>` : `<${p.email}>`)).join("; ");
        const lines = ["----- Original Message ----- ", "From: " + addr(from), "To: " + addr(to), ...(cc.length ? ["Cc: " + addr(cc)] : []), "Sent: " + sent(h), "Subject: " + subj, "", ""];
        const q = d.body.querySelector("span[_moz_quote], blockquote") || [...d.body.childNodes].find(n => /^\s*>/.test(n.textContent));
        d.querySelector(".moz-cite-prefix")?.remove();
        const f = d.createDocumentFragment(); for (const l of lines) { f.append(l, d.createElement("br")); }
        if (q) q.before(f);
      }
    } finally { ed.enableUndo(true); ed.resetModificationCount(); }
  }

  OE.check(COMP, (win, doc) => {
    for (const id of ["msgSubject", "toAddrContainer", "attachmentBucket", "messageEditor", "msgIdentity"]) if (!doc.getElementById(id)) return "compose window: " + id + " missing";
    for (const f of ["GenericSendMessage", "PriorityMenuSelect", "doStatefulCommand", "GetCurrentEditor"]) if (typeof win[f] != "function") return "compose window: " + f + " missing";
    const r = doc.getElementById("messageEditor").getBoundingClientRect();
    return r.width > 100 && r.height > 40 ? "" : "compose window: no room for the text";
  });
}
