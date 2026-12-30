// PANELESS Address Book (oedialogs/): the separate "Address Book - Main Identity" window, contact and group sheets, Select Recipients, Find People.
// Leave this module out (with dialogs/addr.mjs, book.*) and Thunderbird's own address book tab opens instead.
let OE;
const D = "chrome://paneless-oe/content/dialogs/", main = win => (win?.document?.documentElement.getAttribute("windowtype") == "mail:3pane" ? win : OE.S.Services.wm.getMostRecentWindow("mail:3pane")) || win;
let B; const book = () => (B ??= ChromeUtils.importESModule(D + "book.sys.mjs"));
function modal(win, dlg, arg, fallback) { const a = { ...arg, dlg, owner: main(win) }; OE.openDialog(win, D + "host.xhtml", a, { modal: true }); if (a.failed) { OE.log("fallback for " + dlg + ": " + a.failed); fallback?.(); return null; } return a; }
let fw = null;
export function init(core) {
  OE = core; const S = OE.S.Services, tab = win => { const w = main(win); w?.toAddressBook?.(); w?.focus(); }, cmd = (id, fn, en, o) => OE.registerCommand(id, fn, en, o);
  cmd("tools.addressbook", (win, a) => {
    const old = S.wm.getMostRecentWindow("paneless:addressbook"); if (old) { old.focus(); if (a?.after) old.ab?.run(a.after); return old; }
    const [w, h] = S.prefs.getStringPref("paneless.oe.ab.size", "590,430").split(",").map(Number);
    return (main(win) || win).openDialog(D + "book.xhtml", "_blank", `chrome,titlebar,dialog=no,resizable,close,minimizable,centerscreen,width=${w || 590},height=${h || 430}`, { ...a, dlg: "addr", owner: main(win), onfail: e => { OE.log("fallback for the Address Book: " + e); tab(win); } });
  });
  for (const id of ["contact", "group", "folder", "properties", "delete", "find", "print", "action", "refresh", "help"]) cmd("ab." + id, win => win.ab?.run(id), win => !!win.ab?.can(id));
  cmd("ab.new", () => {}, win => !!win.ab);
  const notes = win => main(win), person = a => { let p = a?.card || a; if (typeof p == "string") { const x = OE.S.MailServices.headerParser.parseEncodedHeader(p)[0]; p = { name: x?.name, email: x?.email }; } return p || {}; };
  cmd("contact.new", win => modal(win, "addr-contact", {}, () => tab(win)));
  cmd("contact.properties", (win, a) => { const c = a?.card; if (c) modal(win, c.isMailList ? "addr-group" : "addr-contact", c.isMailList ? { list: book().listOf(c) } : { card: c }, () => tab(win)); }, () => true);
  cmd("find.people", win => { if (fw && !fw.closed) { fw.focus(); return; } fw = OE.openDialog(win, D + "host.xhtml", { dlg: "addr-find", owner: main(win), onfail: e => { fw = null; OE.log("fallback for Find People: " + e); tab(win); } }, { modal: false }); });
  cmd("compose.recipients", (win, a) => { const r = modal(win, "addr-pick", { field: a?.field }); const v = r?.result; if (v) win.OEaddRecipients?.({ to: v.to.map(x => x.mime), cc: v.cc.map(x => x.mime), bcc: v.bcc.map(x => x.mime) }); });
  // contacts of the mail provider (Google): only when the owner asked for them in the wizard, or says Yes here
  cmd("google.contacts", async (win, a) => {
    const who = book().hasOnline("imap.gmail.com") && /gmail|google/.test(a?.host || "") ? "Google" : a?.host?.split(".").slice(-2).join(".") || "online";
    if (a?.ask && OE.messageBox(win, { title: "Address Book", text: `Do you want to use the ${who} contacts of ${a.email} in the Address Book?\n\nThey appear in a folder of their own. Changes that you make there are also made in your ${who} account.`, icon: "question", buttons: ["&Yes", "&No"], def: 0 }) !== 0) return null;
    try { const l = await book().addOnline(a.email, who + " Contacts"); if (!l.length) throw new Error("no address book found"); return l; } catch (e) {
      OE.log("online contacts: " + e); OE.messageBox(win.closed ? main(null) : win, { title: "Address Book", text: `The ${who} contacts of ${a.email} could not be added. Your e-mail account is not affected.\n\nTo try again, open the Address Book, click Tools, and then click Synchronize Now.`, icon: "warning" }); return null; }
  });
  // people met in messages
  const add = (win, name, email) => { if (!email) return; const old = book().find1(email); if (old) { OE.messageBox(win, { title: "Outlook Express", text: `Your address book already contains the entry\n"${book().shown(old)}"`, icon: "info" }); return; } modal(win, "addr-contact", { name: name || email, email }); };
  const pane = win => main(win).document.getElementById("tabmail")?.currentAbout3Pane, hdrs = (win, a) => { if (a?.hdr) return [a.hdr]; const w = win.gMessage ? win : win.messageBrowser?.contentWindow || pane(win); try { return w?.gDBView?.getSelectedMsgHdrs?.() || (w?.gMessage ? [w.gMessage] : []); } catch (e) { return w?.gMessage ? [w.gMessage] : []; } };
  const parse = h => OE.S.MailServices.headerParser.parseEncodedHeader(h || "", null), some = win => hdrs(win).length > 0;
  cmd("tools.addsender", (win, a) => { const l = [...new Map(hdrs(win, a).map(h => parse(h.author)[0]).filter(p => p?.email).map(p => [p.email.toLowerCase(), p])).values()]; if (l.length == 1) return add(win, l[0].name, l[0].email); for (const p of l) book().addPerson(p.name, p.email); }, some);
  cmd("tools.addeveryone", (win, a) => { for (const h of hdrs(win, a)) for (const p of parse(h.recipients)) if (p.email) book().addPerson(p.name, p.email); }, some);
  cmd("address.add", (win, a) => { const p = person(a); add(win, p.name, p.email); }, () => true);
  cmd("address.find", (win, a) => { const p = person(a); OE.openDialog(win, D + "host.xhtml", { dlg: "addr-find", name: p.name || p.email || "", owner: main(win) }, { modal: false }); }, () => true);
  cmd("address.properties", (win, a) => { const p = person(a), c = book().find1(p.email); modal(win, "addr-contact", c ? { card: c } : { name: p.name || p.email, email: p.email }); }, () => true);
  cmd("file.import.addressbook", win => modal(win, "addr-tool", {}, () => main(win).toImport?.("addressBook"))); cmd("file.import.otheraddressbook", win => modal(win, "addr-tool", {}, () => main(win).toImport?.("addressBook")));
  cmd("file.export.addressbook", win => modal(win, "addr-tool", { out: true }, () => main(win).toExport?.()));
}
