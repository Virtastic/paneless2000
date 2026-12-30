/* PANELESS Outlook Express: Windows 2000 look for Thunderbird's own dialogs. Nothing they say or decide is changed. */
const DIALOGS = /^chrome:\/\/(global|mozapps|messenger|messenger-smime|messenger-newsblog|pippki|openpgp|calendar|chat)\/content\/(?!(messenger|messageWindow|messengercompose\/messengercompose|multimessageview|msgAccountCentral|about\w+|addressbook\/aboutAddressBook|AccountManager|am-\w+)\.xhtml).*\.xhtml/;
const COMMON = "chrome://global/content/commonDialog.xhtml";
const PLAIN_TITLES = /^(alert|confirm|confirmation|prompt|error|warning|information|thunderbird|mozilla thunderbird)?$/i;

export function init(OE) {
  OE.sheet(DIALOGS, "tbdialog.css");
  OE.onLoad(DIALOGS, (win, doc) => {
    if (win.browsingContext.topChromeWindow != win) return;                    // a page inside another window
    try { ChromeUtils.importESModule(OE.BASE + "dialogs/caption.sys.mjs").caption(win, { resizable: !/commonDialog/.test(doc.documentURI) }); } catch (e) {}
  });
  // message boxes carry the program's name, as everywhere in Windows
  OE.onLoad(COMMON, (win, doc) => {
    if (/^login to\b/i.test(doc.title) && OE.sendReceive) OE.sendReceive.rejected = true;     // for the Errors tab
    const fix = () => {
      const pw = !doc.getElementById("password1Container").hidden, t = doc.title.trim();
      const n = pw ? "Logon" : PLAIN_TITLES.test(t) || /^(login to|delete|confirm)\b/i.test(t) ? "Outlook Express" : t.replace(/\b(Mozilla )?Thunderbird\b/g, "Outlook Express");
      if (n != t) doc.title = n;
    };
    // Windows asks "Yes / No / Cancel" where Thunderbird has "Save / Don't Save / Cancel"
    const dlg = doc.getElementById("commonDialog"), save = dlg.getButton("accept"), dont = dlg.getButton("extra1");
    if (save.label == "Save" && !dont.hidden) { save.label = "Yes"; save.accessKey = "Y"; if (/^Don.t Save$|^Discard/.test(dont.label)) { dont.label = "No"; dont.accessKey = "N"; } }
    const no = dlg.getButton("cancel");      // "Yes" and "Cancel" with nothing between them is a Yes/No question
    if (save.label == "Yes" && dont.hidden && no.label == "Cancel") { no.label = "No"; no.accessKey = "N"; }
    fix(); new win.MutationObserver(fix).observe(doc.documentElement, { attributes: true, attributeFilter: ["title"] });
  });

  // The attachment question and the spelling check in the layout of Outlook Express: our page lies over Thunderbird's dialog, which goes on
  // working underneath. If a part of it is missing, nothing is laid over it.
  const over = (uri, page, w, h, title, need) => OE.onLoad(uri, (win, doc) => win.setTimeout(() => {
    if (OE.plain || win.closed || need.some(id => !doc.getElementById(id))) return;
    const f = doc.createElementNS("http://www.w3.org/1999/xhtml", "iframe"), root = doc.documentElement;
    f.setAttribute("src", OE.BASE + "win/" + page); f.setAttribute("style", "position:fixed;left:0;top:0;width:" + w + "px;height:" + h + "px;border:0;margin:0;z-index:9");
    f.addEventListener("load", () => { f.focus(); f.contentWindow.focus(); });
    // Thunderbird keeps OK off until the window has been in front for a moment (against surprise clicks). The focus moving into our page is not
    // "leaving the window"; really leaving and coming back is passed on, so the wait starts again as it should.
    win.addEventListener("blur", e => { if (e.target == win && !e.oeReal && Services.focus.activeWindow == win) e.stopImmediatePropagation(); }, true);
    const pass = type => { if (win.closed) return; const e = new win.FocusEvent(type); e.oeReal = true; win.dispatchEvent(e); };
    win.addEventListener("deactivate", () => pass("blur"), true); win.addEventListener("activate", () => pass("focus"), true);
    root.setAttribute("oe-over", "true"); root.append(f);
    const fit = () => { win.resizeTo(w + win.outerWidth - win.innerWidth, h + win.outerHeight - win.innerHeight); };
    if (title) { doc.title = title; root.setAttribute("title", title); } fit(); for (const ms of [60, 250, 700]) win.setTimeout(() => { if (!win.closed) fit(); }, ms);
    OE.onPlain(() => { try { f.remove(); root.removeAttribute("oe-over"); } catch (e) {} });
  }, 0));
  over("chrome://mozapps/content/downloads/unknownContentType.xhtml", "openatt.xhtml", 371, 260, "Open Attachment Warning", ["unknownContentType", "normalBox", "mode", "open", "save", "rememberChoice", "location", "defaultHandler", "chooseButton"]);
  over("chrome://messenger/content/messengercompose/EdSpellCheck.xhtml", "spelling.xhtml", 401, 180, "Spelling", ["MisspelledWord", "ReplaceWordInput", "SuggestedList", "Ignore", "IgnoreAll", "Replace", "ReplaceAll", "AddToDictionary", "CheckWord", "Close"]);
}
