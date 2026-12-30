/* PANELESS Outlook Express: the window a message opens in (messageWindow.xhtml). */
import { ctx, hdrs } from "chrome://paneless-oe/content/oe-ctx.sys.mjs";
import { UI } from "chrome://paneless-oe/content/oe-ui.sys.mjs";

const MSG = "chrome://messenger/content/messageWindow.xhtml";

export function init(OE) {
  const { S } = OE, pref = Services.prefs;
  OE.sheet(MSG, "frame.css"); OE.sheet(MSG, "msgwindow.css");

  OE.onEarly(MSG, (win, doc) => {
    doc.documentElement.setAttribute("icon", "oemessage");           // chrome/icons/default/oemessage*.png
    const r = doc.documentElement;
    if (Services.xulStore.hasValue(MSG, r.id, "width")) return;
    r.setAttribute("width", Math.min(win.screen.availWidth - 20, 640)); r.setAttribute("height", Math.min(win.screen.availHeight - 40, 480));
  });

  OE.onDocument(MSG, (win, doc) => {
    const root = doc.documentElement, box = doc.getElementById("mail-toolbox"), mb = doc.getElementById("mail-menubar"), bar = doc.getElementById("mail-toolbar-menubar2") || mb.parentNode.closest("toolbar") || mb.parentNode;
    root.setAttribute("paneless-oe", "message");
    const el = (t, a, ...k) => OE.el(doc, t, a, ...k);
    bar.setAttribute("autohide", "false"); bar.removeAttribute("inactive"); bar.classList.add("oe-band"); bar.id ||= "oe-menuband";
    bar.prepend(el("div", { class: "oe-grip" }));
    bar.append(el("div", { class: "oe-flag" }));
    UI.menubar(OE, win, mb, UI.MENUS.message);
    const tb = el("div", { id: "oe-toolbar", class: "oe-band" }), end = el("div", { class: "oe-band-end" });
    box.after(tb, end);
    UI.toolbar(OE, win, tb, [
      { c: "message.reply", n: 32, l: "Reply", tip: "Reply to Sender" }, { c: "message.replyall", n: 33, l: "Reply All", tip: "Reply All" }, { c: "message.forward", n: 9, l: "Forward", tip: "Forward" }, 0,
      { c: "message.print", n: 29, l: "Print", tip: "Print" }, { c: "message.delete", n: 5, l: "Delete", tip: "Delete" }, 0,
      { c: "go.previous", n: 51, l: "Previous", tip: "Previous" }, { c: "go.next", n: 50, l: "Next", tip: "Next" }, 0,
      { c: "tools.addressbook", n: 0, l: "Addresses", tip: "Address Book" },
    ]);
    const status = el("div", { id: "oe-status" });
    const old = doc.getElementById("status-bar"); old ? old.after(status) : root.append(status);
    UI.statusbar(OE, win, status, [{ id: "oe-count", flex: "1 1 0" }]);
    UI.cues(OE, win);
    UI.keys(OE, win, UI.KEYS.message, ["mailKeys", "browserKeys"]);
    const vis = () => { const on = pref.getBoolPref("paneless.oe.msg.toolbar", true); tb.hidden = !on; status.hidden = !pref.getBoolPref("paneless.oe.msg.status", true); };
    vis(); win.oeBars = vis;
    // the title is the subject alone
    const title = () => { if (OE.plain || win.closed) return; const h = hdrs(win)[0], t = h ? h.mime2DecodedSubject || "(No Subject)" : ""; const want = h ? (h.flags & Ci.nsMsgMessageFlags.HasRe && !/^re:/i.test(t) ? "Re: " + t : t) : ""; if (want && doc.title != want) doc.title = want; };
    win.addEventListener("DOMTitleChanged", title); win.addEventListener("MsgLoaded", () => { title(); UI.refresh(win); }, true);
    new win.MutationObserver(title).observe(root.querySelector("title") || root, { childList: true, characterData: true, subtree: true, attributes: true, attributeFilter: ["title"] });
    for (const topic of ["mail:updateToolbarItems"]) { const f = () => UI.refresh(win); Services.obs.addObserver(f, topic); win.addEventListener("unload", () => Services.obs.removeObserver(f, topic), { once: true }); }
    OE.onPlain(() => { for (const e of [tb, end, status, ...doc.querySelectorAll(".oe-grip, .oe-flag")]) e?.remove(); bar.classList.remove("oe-band"); });
  });

  const kindMsg = win => ctx(win).kind == "message";
  OE.registerCommand("view.toolbar", win => { const k = kindMsg(win) ? "paneless.oe.msg.toolbar" : "paneless.oe.compose.toolbar"; pref.setBoolPref(k, !pref.getBoolPref(k, true)); win.oeBars?.(); }, () => true,
    { checked: win => pref.getBoolPref(kindMsg(win) ? "paneless.oe.msg.toolbar" : "paneless.oe.compose.toolbar", true) });
  OE.registerCommand("view.statusbar", win => { const k = kindMsg(win) ? "paneless.oe.msg.status" : "paneless.oe.compose.status"; pref.setBoolPref(k, !pref.getBoolPref(k, true)); win.oeBars?.(); }, () => true,
    { checked: win => pref.getBoolPref(kindMsg(win) ? "paneless.oe.msg.status" : "paneless.oe.compose.status", true) });

  OE.onLoad(MSG, (win, doc) => {
    const fb = win.MsgStatusFeedback;
    if (fb?.setOverLink) { const over = fb.setOverLink; fb.setOverLink = function (u, ...r) { if (OE.plain) return over.call(this, u, ...r); try { u = Services.textToSubURI.unEscapeURIForUI(u); } catch (e) {} UI.prompt(win, u || null); return undefined; }; }
  });
  OE.check(MSG, (win, doc) => (doc.querySelectorAll("#mail-menubar > menu.oe-menu").length < 6 ? "message window menus missing" : !win.messageBrowser ? "message window changed" : ""));
}
