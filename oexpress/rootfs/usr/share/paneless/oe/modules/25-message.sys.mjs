/* PANELESS Outlook Express: the message itself (about:message), in the preview pane and in the message window: grey header,
 * attachments, and Outlook Express's information line in place of Thunderbird's notification bars. Nothing here changes what
 * is blocked: remote pictures, scripts, junk and scam checks stay Thunderbird's; if a notice cannot be shown our way, the
 * original bar stays visible. */
import { ctx, hdrs } from "chrome://paneless-oe/content/oe-ctx.sys.mjs";
import { UI } from "chrome://paneless-oe/content/oe-ui.sys.mjs";

const AM = "about:message", ZOOM = [0.77, 0.85, 1, 1.23, 1.54];

export function init(OE) {
  const { S } = OE, pref = Services.prefs;
  OE.sheet(AM, "message.css");

  const textZoom = () => ZOOM[pref.getIntPref("paneless.oe.textsize", 2)] || 1;
  for (let n = 0; n < 5; n++)
    OE.registerCommand("textsize." + n, () => {
      pref.setIntPref("paneless.oe.textsize", n);
      for (const w of Services.wm.getEnumerator(null)) { const b = ctx(w).am?.getMessagePaneBrowser?.(); if (b) b.browsingContext.textZoom = textZoom(); }
    }, win => hdrs(win).length > 0, { checked: () => pref.getIntPref("paneless.oe.textsize", 2) == n });
  OE.registerCommand("textsize.fixed", win => { pref.setBoolPref("mail.fixed_width_messages", !pref.getBoolPref("mail.fixed_width_messages", false)); ctx(win).am?.ReloadMessage?.(); },
    win => hdrs(win).length > 0, { checked: () => pref.getBoolPref("mail.fixed_width_messages", false) });
  const allKey = win => (ctx(win).kind == "compose" ? "paneless.oe.compose.allheaders" : "paneless.oe.allheaders");
  OE.registerCommand("view.allheaders", win => {
    const k = allKey(win), on = !pref.getBoolPref(k, false);
    pref.setBoolPref(k, on);
    if (ctx(win).kind == "compose") { win.document.getElementById("addressRowBcc")?.classList.toggle("hidden", !on && !win.document.querySelector("#bccAddrContainer mail-address-pill")); win.oeHeaders?.(); }
    else ctx(win).am?.oeHeader?.();
  }, win => ["message", "compose"].includes(ctx(win).kind), { checked: win => pref.getBoolPref(allKey(win), false) });

  // ---- right-click on the text of a message: the menu of inetres.dll. Thunderbird's own menu items do the work.
  for (const uri of ["about:3pane", AM]) OE.onLoad(uri, w => {
    const old = w.openContextMenu, m = w.mailContextMenu;
    if (typeof old != "function" || typeof m?.setAsMessagePaneContextMenu != "function" || typeof m.onMailContextMenuCommand != "function") return;
    w.openContextMenu = (msg, browser, actor) => {
      if (OE.plain || browser.id != "messagepane" || w.browsingContext.parent != w.browsingContext.top) return old(msg, browser, actor);
      try {
        const c = msg.data.context, s = msg.data.selectionInfo, top = w.browsingContext.topChromeWindow;
        m.setAsMessagePaneContextMenu(msg.data, msg.target.browsingContext);
        const go = (l, id, on) => ({ l, off: !on, fn: () => m.onMailContextMenuCommand({ target: { id: "mailContext-" + id, dataset: {} } }) });
        UI.open(OE, top, [
          go("&Copy", "copy", s && !s.docSelectionIsCollapsed), go("Copy Shortc&ut", c.onMailtoLink ? "copyemail" : "copylink", c.onLink), go("Save &Target As...", "savelink", c.onLink && !c.onMailtoLink), 0,
          go("&Save Picture As...", "saveimage", c.onLoadedImage), { l: "Save &Background As...", off: true }, 0,
          go("Select &All", "selectall", true),
        ], { target: top.document.documentElement, screenX: c.screenXDevPx / top.devicePixelRatio, screenY: c.screenYDevPx / top.devicePixelRatio });
        return true;
      } catch (e) { OE.err("message menu", e); return old(msg, browser, actor); }
    };
  });

  // ---- attachments
  const fileSize = n => (n >= 1048576 ? (n / 1048576).toFixed(2) + " MB" : n >= 1024 ? (n / 1024).toFixed(n < 10240 ? 2 : 1).replace(/\.?0+$/, "") + " KB" : n + " bytes");
  OE.attachLabel = a => a.name + (a.size > 0 ? ` (${fileSize(a.size)})` : "");
  const icon = a => "moz-icon://" + encodeURIComponent((a.name || "file").replace(/[/\\]/g, "_")) + "?size=16&contentType=" + (/^[\w.+-]+\/[\w.+-]+$/.test(a.contentType || "") ? a.contentType : "");
  OE.attachIcon = icon;
  const atts = win => (ctx(win).am?.currentAttachments || []).filter(a => !a.isDeleted);
  // Programs and scripts always ask before they are opened, as in Outlook Express: "Always ask" cannot be switched off for them
  const RISKY = /\.(exe|com|bat|cmd|pif|scr|msi|msp|cpl|lnk|reg|inf|vb|vbs|vbe|js|jse|ws|wsf|wsh|hta|chm|hlp|deb|sh|run|desktop|appimage)$/i;
  const alwaysAsk = a => {
    const ext = RISKY.exec(a.name || "")?.[1].toLowerCase(); if (!ext) return;
    const m = Cc["@mozilla.org/mime;1"].getService(Ci.nsIMIMEService).getFromTypeAndExtension(a.contentType, ext);
    if (!m.alwaysAskBeforeHandling) { m.alwaysAskBeforeHandling = true; Cc["@mozilla.org/uriloader/handler-service;1"].getService(Ci.nsIHandlerService).store(m); }
  };
  const openAtt = (am, a) => { try { alwaysAsk(a); const p = a.open(am.browsingContext); p?.catch?.(e => OE.err("open attachment", e)); } catch (e) { OE.err("open attachment", e); } };
  const saveAtt = (am, a) => { const p = a.save(am.browsingContext); p?.catch?.(e => OE.err("save attachment", e)); };
  // PDF files open in their own program, after the same question as every other file, not in a Thunderbird tab (set once; can be changed)
  if (!pref.getBoolPref("paneless.oe.pdfset", false)) try {
    const m = Cc["@mozilla.org/mime;1"].getService(Ci.nsIMIMEService).getFromTypeAndExtension("application/pdf", "pdf");
    if (m.preferredAction == Ci.nsIHandlerInfo.handleInternally) { m.preferredAction = Ci.nsIHandlerInfo.useSystemDefault; m.alwaysAskBeforeHandling = true; Cc["@mozilla.org/uriloader/handler-service;1"].getService(Ci.nsIHandlerService).store(m); }
    pref.setBoolPref("paneless.oe.pdfset", true);
  } catch (e) { OE.err("pdf", e); }
  OE.registerCommand("attachment.open", (win, a) => openAtt(ctx(win).am, a), () => true);
  OE.registerCommand("attachment.saveas", (win, a) => saveAtt(ctx(win).am, a), () => true);
  OE.registerCommand("message.saveattachments", win => {
    const am = ctx(win).am, list = atts(win);
    if (!list.length) return;
    win.openDialog(OE.BASE + "win/saveattach.xhtml", "_blank", "chrome,titlebar,dialog=yes,modal=yes,centerscreen,resizable=no", { list, am, OE });
  }, win => ["main", "message"].includes(ctx(win).kind) && atts(win).length > 0);

  // ---- header
  const names = v => {
    const out = [];
    try { for (const a of S.MailServices.headerParser.parseDecodedHeader(v || "")) out.push(a.group ? a.name : { name: a.name || a.email, email: a.email }); } catch (e) { if (v) out.push({ name: v, email: "" }); }
    return out.map(n => (typeof n == "string" ? { name: n, email: "" } : n));
  };
  // a name that is somebody else's address could mislead: then the address is shown with it
  const shown = p => (p.email && p.name != p.email && /@/.test(p.name) ? `${p.name} <${p.email}>` : p.name);
  const people = (am, doc, v) => {
    const top = am.browsingContext.topChromeWindow;
    return names(v).flatMap((p, i) => {
      const e = OE.el(doc, "span", { class: "oe-person", title: p.email && p.email != p.name ? p.email : null }, shown(p));
      e.addEventListener("dblclick", () => p.email && OE.run("address.properties", top, p));
      e.addEventListener("contextmenu", ev => { ev.preventDefault(); ev.stopPropagation(); UI.open(OE, top, UI.MENUS.addressContext.map(m => (m ? { ...m, arg: p } : 0)), ev); });
      return i ? ["; ", e] : [e];
    });
  };
  const longDate = am => {
    const h = am.gMessage, d = h ? new Date(h.date / 1000) : new Date(am.currentHeaderData.date?.headerValue || Date.now());
    return d.toLocaleDateString("en-US", { weekday: "long", month: "long", day: "2-digit", year: "numeric" }) + " " + d.toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit" });
  };

  const build = (am, doc, own) => {
    const el = (t, a, ...k) => OE.el(doc, t, a, ...k), H = am.currentHeaderData || {}, val = k => H[k]?.headerValue || "";
    const host = doc.getElementById("oe-header"), top = am.browsingContext.topChromeWindow;
    if (!am.gMessage && !val("from") && !val("subject")) { host.replaceChildren(); return; }
    const news = val("newsgroups"), list = (am.currentAttachments || []).filter(a => !a.isDeleted);
    if (!own) {
      host.replaceChildren(
        el("div", { class: "l" }, el("b", {}, "From:"), " ", ...people(am, doc, val("from")), el("b", { class: "to" }, news ? "Newsgroups:" : "To:"), " ", ...(news ? [news] : people(am, doc, val("to")))),
        el("div", { class: "l" }, el("b", {}, "Subject:"), " ", val("subject")));
      if (list.length) {
        const b = el("button", { id: "oe-clip", tabindex: "-1", title: "Attachments" });
        b.addEventListener("mousedown", e => {
          if (e.button) return;
          e.preventDefault(); b.setAttribute("open", "true");
          UI.open(OE, top, [...list.map(a => ({ l: OE.attachLabel(a).replace(/&/g, "&&"), icon: icon(a), fn: () => openAtt(am, a) })), 0, { l: "&Save Attachments...", c: "message.saveattachments" }], b, () => b.removeAttribute("open"), "after_end");
        });
        host.append(b);
      }
      return;
    }
    const rows = [["From:", people(am, doc, val("from"))], ["Date:", [longDate(am)]]];
    if (news) rows.push(["Newsgroups:", [news]]); else rows.push(["To:", people(am, doc, val("to"))]);
    if (val("cc")) rows.push(["Cc:", people(am, doc, val("cc"))]);
    if (pref.getBoolPref("paneless.oe.allheaders", false)) for (const [k, l] of [["bcc", "Bcc:"], ["reply-to", "Reply To:"], ["organization", "Organization:"]]) if (val(k)) rows.push([l, k == "organization" ? [val(k)] : people(am, doc, val(k))]);
    rows.push(["Subject:", [val("subject")]]);
    host.replaceChildren(...rows.map(([l, v]) => el("div", { class: "row" }, el("label", {}, l), el("div", { class: "v" }, ...v))));
    if (list.length) {
      const box = el("div", { class: "v atts", tabindex: "0" });
      for (const a of list) {
        const it = el("span", { class: "att" }, el("img", { src: icon(a), width: 16, height: 16, alt: "" }), el("span", {}, OE.attachLabel(a)));
        it.addEventListener("mousedown", () => { for (const o of box.children) o.classList.toggle("selected", o == it); });
        it.addEventListener("dblclick", () => openAtt(am, a));
        it.addEventListener("contextmenu", e => {
          e.preventDefault(); e.stopPropagation(); for (const o of box.children) o.classList.toggle("selected", o == it);
          UI.open(OE, top, [{ l: "&Open", fn: () => openAtt(am, a) }, { l: "&Print", off: true }, 0, { l: "Save &As...", fn: () => saveAtt(am, a) }, { l: "Save A&ll...", c: "message.saveattachments" }, { l: "&Quick View", off: true }], e);
        });
        box.append(it);
      }
      host.append(el("div", { class: "row" }, el("label", {}, "Attach:"), box));
    }
  };

  // ---- notices
  const known = {
    remoteContent: () => ({ text: "Some pictures have been blocked to help prevent the sender from identifying your computer. Click here to download pictures.", run: am => am.LoadMsgWithRemoteContent(),
      menu: am => { const from = names(am.currentHeaderData.from?.headerValue)[0]?.email; return [{ l: "&Download Pictures", fn: () => am.LoadMsgWithRemoteContent() }, 0,
        from && { l: `&Always Download Pictures From ${from}`, fn: () => am.allowRemoteContentForURI("chrome://messenger/content/email=" + from) }].filter(x => x !== false && x !== undefined && x !== ""); } }),
    maybeScam: () => ({ cls: "warn", text: "This message may be a scam: it could be pretending to come from somebody you trust. Do not enter passwords or card numbers. Click here for options.",
      menu: am => [{ l: "&Ignore This Warning for This Message", fn: () => am.IgnorePhishingWarning() }] }),
    junkContent: () => ({ text: "This message was marked as junk mail. If it is not junk, click here.", run: (am, n) => n.querySelectorAll("button")[n.querySelectorAll("button").length - 1]?.click() || am.commandController.doCommand("cmd_markAsNotJunk") }),
    draftMsgContent: () => ({ text: "This message has not been sent. Click here to edit it.", run: am => am.MsgComposeDraftMessage() }),
  };
  // ---- a meeting request. What is possible is decided by Thunderbird's own invitation bar (imip-bar.js), which stays hidden underneath: our
  // buttons start its actions, so its rules hold (nothing is sent before a click, never an answer to an encrypted invitation).
  const ANSWERS = [["Accept", "ACCEPTED", "You accepted this invitation."], ["Tentative", "TENTATIVE", "You accepted this invitation tentatively."], ["Decline", "DECLINED", "You declined this invitation."]];
  const wait = (am, ok) => new Promise(res => { let n = 0; const t = am.setInterval(() => { if (ok() || ++n > 50) { am.clearInterval(t); res(ok()); } }, 100); });
  /** The calendar the answer is kept in is off until it is needed: the first answer turns on the one on this computer. */
  const calendarOn = async am => {
    const { cal } = am, man = cal.manager;
    if (man.getCalendars().some(c => cal.acl.isCalendarWritable(c))) return true;
    let c = man.getCalendars().find(x => x.type == "storage" && !x.readOnly);
    if (!c) { c = man.createCalendar("storage", Services.io.newURI("moz-storage-calendar://")); c.name = "Home"; man.registerCalendar(c); }
    c.setProperty("disabled", false);
    const item = am.calImipBar.loadingItipItem; if (!item) return false;
    am.calImipBar.showImipBar(item, item.receivedMethod);                     // Thunderbird looks at the message once more, now with a calendar
    return wait(am, () => am.calImipBar.itipItem == item && !!am.calImipBar.actionFunc);
  };
  const invitation = (am, doc) => {
    const bar = doc.getElementById("imip-bar"), I = am.calImipBar, uri = am.gMessageURI;
    if (!bar || bar.collapsed || !I?.loadingItipItem) return null;
    const line = (text, ...b) => OE.el(doc, "div", { class: "oe-notice invite", "data-value": "invitation" }, OE.el(doc, "i", {}), OE.el(doc, "span", {}, text), ...b);
    if (am.oeAnswer?.uri == uri) return line(am.oeAnswer.text);
    const shown = id => { const b = doc.getElementById(id); return b && !b.hidden ? b : null; }, locked = am.gEncryptedURIService?.isEncrypted(uri);
    const off = shown("imipGoToCalendarButton"), method = I.loadingItipItem.receivedMethod, words = off ? am.cal.itip.getMethodText(method) : bar.querySelector(".msgNotificationBarText").textContent;
    const button = (label, fn) => {
      const b = OE.el(doc, "button", { type: "button" }, OE.el(doc, "span", {}, label));
      b.addEventListener("click", async e => {
        e.stopPropagation(); for (const x of b.parentNode.querySelectorAll("button")) x.disabled = true;
        try { await fn(); } catch (x) { OE.err("invitation", x); }
        if (am.gMessageURI == uri) redraw(am, doc);
      });
      return b;
    };
    const ready = async () => { if (await calendarOn(am) && am.gMessageURI == uri) return true; if (am.gMessageURI == uri) OE.messageBox(am.browsingContext.topChromeWindow, { text: "The calendar could not be opened. Your answer has not been sent.", icon: "error" }); return false; };
    // an answer given here: what became of it (27-answers)
    const asked = I.loadingItipItem.getItemList()[0]?.organizer, who = asked?.commonName || asked?.id?.replace(/^mailto:/i, "") || "the organizer";
    const N = OE.answers, key = N?.key(am), state = method == "REQUEST" && !locked && N ? N.status(key) : "", said = ANSWERS.find(a => a[1] == N?.answer(key))?.[2] || "";
    const fate = { busy: "Your answer is being saved in the Outbox.", sending: `The answer is being sent to ${who}.`, waiting: `The answer to ${who} is waiting in the Outbox. It is sent with Send/Recv.`, sent: `The answer was sent to ${who}.` }[state];
    if (fate) return line((state == "busy" ? "" : said + "  ") + fate, ...["imipDetailsButton"].map(shown).filter(Boolean).map(b => button("Details...", () => b.doCommand())));
    if (state == "lost" || shown("imipAcceptButton") || shown("imipAcceptRecurrencesButton") || (off && method == "REQUEST")) {
      return line((state == "lost" ? "Your answer has not been sent. You can answer again." : words) + (locked ? "  It is encrypted: your answer is kept in your calendar, but not sent." : ""), ...ANSWERS.map(([l, st, done]) => button(l, async () => {
        if (!locked && N) {
          if (!S.MailServices.accounts.allIdentities.length) { OE.needAccount(am.browsingContext.topChromeWindow); return; }
          if (await ready() && await N.click(am, st) == "server") am.oeAnswer = { uri, text: done + "  The server of your calendar sends the answer." };
        } else if (await ready() && I.executeAction(st, "AUTO")) am.oeAnswer = { uri, text: done + (locked ? "  No answer was sent." : "") };
      })));
    }
    if (off) return line(words, ...(method == "PUBLISH" ? [button("Add to Calendar", async () => { if (await ready() && I.executeAction()) am.oeAnswer = { uri, text: "The meeting has been added to your calendar." }; })] : []));
    return line(words, ...["imipAddButton", "imipUpdateButton", "imipDeleteButton", "imipReconfirmButton", "imipDeclineCounterButton", "imipRescheduleButton", "imipDetailsButton"].map(shown).filter(Boolean).map(b => button(b.getAttribute("label").replace("\u2026", "..."), () => b.doCommand())));
  };
  const redraw = (am, doc) => { try { notices(am, doc); } catch (e) { doc.documentElement.removeAttribute("oe-notices-ok"); OE.err("notices", e); } };
  const notices = (am, doc) => {
    const src = doc.getElementById("mail-notification-top"), host = doc.getElementById("oe-notices"), top = am.browsingContext.topChromeWindow;
    host.replaceChildren(...[invitation(am, doc)].filter(Boolean));
    for (const n of src.querySelectorAll("notification-message")) {
      const v = n.getAttribute("value");
      if (v == "mdnRequested") {
        if (n.oeAsked) continue;
        n.oeAsked = true;
        am.setTimeout(() => {                                  // Outlook Express asked in a box
          const r = OE.messageBox(top, { text: "The message sender has requested a response to indicate that you have read this message.  Would you like to send a receipt?", icon: "question", buttons: ["&Yes", "&No"] });
          r == 0 ? am.SendMDNResponse() : am.IgnoreMDNResponse();
          n.close?.();
        }, 0);
        continue;
      }
      // any other notice: its own words (they can arrive a moment after the bar), its own buttons as a menu, nothing chosen by a plain click
      const words = (n.messageText?.textContent || n.message || n.getAttribute("label") || "").trim(), acts = [...n.querySelectorAll("button, .notification-button")].filter(b => !b.hidden && (b.label || b.textContent).trim());
      if (!known[v] && !words && (n.oeTries = (n.oeTries || 0) + 1) < 8) { am.setTimeout(() => { if (n.isConnected) notices(am, doc); }, 120); continue; }
      const k = known[v]?.() || { text: (words || "There is a notice about this message.") + (acts.length ? "  Click here for options." : ""), cls: /critical|warning|error/.test(n.getAttribute("type") || "") ? "warn" : "",
        menu: acts.length ? () => acts.map(b => ({ l: (b.label || b.textContent).trim().replace(/&/g, "&&"), fn: () => b.click() })) : null };
      const line = OE.el(doc, "div", { class: "oe-notice " + (k.cls || ""), "data-value": v }, OE.el(doc, "i", {}), OE.el(doc, "span", {}, k.text));
      const menu = e => { e.preventDefault(); e.stopPropagation(); if (k.menu) UI.open(OE, top, k.menu(am), e); };
      line.addEventListener("click", e => { if (e.button) return; if (k.run) k.run(am, n); else menu(e); });
      line.addEventListener("contextmenu", menu);
      host.append(line);
    }
    doc.documentElement.toggleAttribute("oe-notices-ok", true);
  };

  OE.onLoad(AM, (am, doc) => {
    const box = doc.getElementById("singleMessage"), top = am.browsingContext.topChromeWindow;
    if (!box) throw new Error("singleMessage missing");
    const own = ctx(top).kind == "message" || am.parent == top;     // its own window (or tab): the tall header
    doc.documentElement.setAttribute("paneless-oe", own ? "window" : "preview");
    const head = OE.el(doc, "div", { id: "oe-header" }), lines = OE.el(doc, "div", { id: "oe-notices" });
    box.after(head, lines);
    am.oeHeader = () => { try { build(am, doc, own); doc.documentElement.toggleAttribute("oe-header-ok", true); } catch (e) { doc.documentElement.removeAttribute("oe-header-ok"); OE.err("header", e); } };
    am.gMessageListeners.push({ onStartHeaders() {}, onEndHeaders: am.oeHeader, onEndAttachments: am.oeHeader });
    am.oeHeader(); am.oeNotices = () => { if (doc.documentElement.hasAttribute("oe-notices-ok")) redraw(am, doc); };
    const watch = () => redraw(am, doc), imip = doc.getElementById("imip-bar");
    if (imip) new am.MutationObserver(watch).observe(imip, { attributes: true, attributeFilter: ["hidden", "collapsed"], childList: true, characterData: true, subtree: true });
    new am.MutationObserver(watch).observe(doc.getElementById("mail-notification-top"), { childList: true, subtree: true });
    const b = am.getMessagePaneBrowser();
    const style = () => {
      try {
        const w = b.contentWindow;
        if (w && !w.oeStyled && !/^about:blank/.test(w.document.documentURI)) { w.windowUtils.loadSheetUsingURIString(OE.BASE + "skin/mailbody.css", w.windowUtils.USER_SHEET); w.oeStyled = true; }
        b.browsingContext.textZoom = textZoom();
      } catch (e) { OE.err("message style", e); }
    };
    b.addEventListener("DOMContentLoaded", style, true);
    b.addEventListener("pageshow", style, true);
    // right-click in the message: Outlook Express's short menu, when the click is not on a link, picture or field
    OE.onPlain(() => { head.remove(); lines.remove(); });
  });

  OE.check(AM, (am, doc) => {
    if (!Array.isArray(am.gMessageListeners) || typeof am.currentHeaderData != "object") return "message header data changed";
    for (const f of ["LoadMsgWithRemoteContent", "IgnorePhishingWarning", "getMessagePaneBrowser"]) if (typeof am[f] != "function") return f + " missing";
    if (!doc.getElementById("mail-notification-top")) return "notification area missing";
    return "";
  });
}
