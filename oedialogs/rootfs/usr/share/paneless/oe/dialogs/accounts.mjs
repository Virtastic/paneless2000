// Internet Accounts (Tools > Accounts) and the property sheets of mail, news and directory service accounts.
// Every control reads and writes Thunderbird's own account objects. What Outlook Express had and Thunderbird has not is greyed.
import { OE, MailServices, Page, Sheet, TabBox, ListView, X, Y, el, px, icon, size, title, msg, ask, child, menu, ui, cap, close, setText, dialog, prefs, guard, focusFirst, arg, winPath } from "chrome://paneless-oe/content/dialogs/engine.mjs";
import { OAuth2Providers } from "resource:///modules/OAuth2Providers.sys.mjs";
const { runAfter } = ChromeUtils.importESModule("chrome://paneless-oe/content/dialogs/open.sys.mjs");
const T = Ci.nsMsgSocketType, A = Ci.nsMsgAuthMethod, AC = MailServices.accounts, TITLE = { title: "Internet Accounts" };
const ICON = { mail: "acct-100", news: "acct-101", dir: "acct-103" };
export const ico = (n, s = 16) => `background-image:url("chrome://paneless-oe/content/dialogs/art/${n}-${s}.png")`;
const own = win => win.arguments?.[0]?.owner || Services.wm.getMostRecentWindow("mail:3pane");

export function listAccounts() {
  const o = [];
  for (const a of AC.accounts) {
    const s = a.incomingServer; if (!s || ["none", "rss", "im"].includes(s.type)) continue;
    const kind = s.type == "nntp" ? "news" : "mail", def = kind == "mail" && AC.defaultAccount?.key == a.key;
    o.push({ kind, acc: a, name: s.prettyName, def, type: (kind == "mail" ? "mail" : "news") + (def ? " (default)" : "") });
  }
  for (const d of MailServices.ab.directories) if (d.dirType == Ci.nsIAbManager.LDAP_DIRECTORY_TYPE) o.push({ kind: "dir", dir: d, name: d.dirName, type: "directory service" });
  return o;
}
const tbSettings = (server, page = null) => { const w = own(window); w.MsgAccountManager?.(page, server); w.focus(); };

export async function main() {
  cap.help = true;
  const p = new Page(document.body, "a101", { hide: [2048, 2023, 2022], lists: { 2022: { header: false } } }); size(p.w, p.h); title("Internet Accounts");
  const TABS = [["All"], ["Mail", "mail"], ["News", "news"], ["Directory Service", "dir"]], t = p.c[2023];
  const tb = new TabBox(p.el, t.x, t.y, t.w, t.h, TABS.map(x => x[0])); let tab = 1;
  const lv = new ListView(p.el, { cols: [{ t: "Account", w: 113 }, { t: "Type", w: 114 }, { t: "Connection", w: 114 }], enter: true }); px(lv.el, p.c[2022].x, p.c[2022].y, p.c[2022].w, p.c[2022].h); lv.el.style.zIndex = 5;
  p.c[2019].el.append(el("i", "arrow")); p.c[2019].el.classList.add("keep");
  p.enable(2041, false);
  const fill = sel => {
    const k = TABS[tab][1], rows = listAccounts().filter(a => !k || a.kind == k).map(a => ({ cells: [a.name, a.type, a.kind == "dir" ? "Local Area Network" : "Any Available"], icon: ico(ICON[a.kind]), data: a }));
    lv.items = rows; const r = rows.find(x => (x.data.acc?.key || x.data.dir?.dirPrefId) == sel) || rows[0]; lv.select(r || null); if (!r) upd();
  };
  const cur = () => lv.current?.data, id = a => a && (a.acc?.key || a.dir?.dirPrefId);
  const upd = () => { const a = cur(); p.enable([2020, 2021], !!a); p.enable(2028, !!a && a.kind == "mail" && !a.def); p.enable(2025, !!listAccounts().length); };
  lv.onselect = upd; tb.strip.onselect = i => { tab = i; fill(); };
  const add = type => { OE.run("account.new", window, { type, onclosed: a => { if (!window.closed) { fill(a.result); window.focus(); } } }); };
  p.on(2019, () => menu([{ t: "&Mail...", run: () => add("mail") }, { t: "&News...", run: () => add("news") }, { t: "&Directory Service...", run: () => add("ldap") }], p.c[2019].el, { side: true }));
  p.on(2021, () => props(cur())); lv.ondbl = () => props(cur());
  p.on(2028, () => { AC.defaultAccount = cur().acc; AC.saveAccountInfo(); fill(id(cur())); });
  p.on(2020, () => { remove(cur()); fill(); });
  p.on(2024, () => { const w = own(window); close(); runAfter(w, "file.import.mailaccount"); });
  p.on(2025, () => { const w = own(window); close(); runAfter(w, "backup.export"); });
  p.c[1].el.addEventListener("click", () => close());
  const props = a => {
    if (!a) return;
    if (a.kind == "mail" && !["imap", "pop3"].includes(a.acc.incomingServer.type)) { tbSettings(a.acc.incomingServer); close(); return; }
    child("accounts-" + { mail: "mailprops", news: "newsprops", dir: "dirprops" }[a.kind], { key: id(a), owner: own(window) }); fill(id(a));
  };
  const L = { QueryInterface: ChromeUtils.generateQI(["nsIIncomingServerListener"]), onServerLoaded() { setTimeout(() => fill(id(cur())), 0); }, onServerUnloaded() { setTimeout(() => fill(), 0); }, onServerChanged() {} };
  AC.addIncomingServerListener(L); addEventListener("unload", () => AC.removeIncomingServerListener(L));
  tb.strip.select(listAccounts().some(a => a.kind == "mail") || arg.tab !== undefined ? (arg.tab ?? 1) : 1); ui.tab = d => tb.strip.step(d); focusFirst(lv.el);
}

/** asks first, says what happens to the mail on this computer, keeps it unless the box is ticked */
export function remove(a) {
  if (!a) return false;
  const q = `Are you sure you want to delete the '${a.name}' Account?`;
  if (a.kind == "dir") { if (!ask(q, { ...TITLE, icon: "warning", def: 1 })) return false; MailServices.ab.deleteAddressBook(a.dir.URI); return true; }
  const s = a.acc.incomingServer, dir = s.localPath, prof = Services.dirsvc.get("ProfD", Ci.nsIFile); let can = false;
  try { dir.normalize(); prof.normalize(); can = dir.exists() && prof.contains(dir) && !s.isDeferredTo && !(s instanceof Ci.nsIPop3IncomingServer && s.deferredToAccount); } catch (e) {}
  const what = s.type == "pop3" ? `The messages of this account are stored on this computer and may exist nowhere else. They stay in this folder, but Outlook Express no longer shows them:\n${winPath(dir?.path || "")}`
    : s.type == "imap" ? "The messages stay on the mail server. Only the copies on this computer are no longer used." : "The newsgroups stay on the news server. Only the copies on this computer are no longer used.";
  const o = { text: q + "\n\n" + what, ...TITLE, icon: "warning", buttons: ["&Yes", "&No"], def: 1, check: can ? (s.type == "pop3" ? "Also &delete the messages stored on this computer for good" : "Also &delete the copies stored on this computer") : undefined };
  if (OE.messageBox(window, o) !== 0) return false;
  const files = !!o.checked, smtp = a.acc.defaultIdentity?.smtpServerKey;
  try { s.forgetPassword(); } catch (e) {}
  AC.removeAccount(a.acc, files);
  if (smtp && ![...AC.allIdentities].some(i => i.smtpServerKey == smtp)) { try { const o2 = MailServices.outgoingServer.getServerByKey(smtp); if (o2) { try { o2.forgetPassword(); } catch (e) {} MailServices.outgoingServer.deleteServer(o2); } } catch (e) { OE.log("remove smtp: " + e); } }
  AC.saveAccountInfo(); Services.prefs.savePrefFile(null); return true;
}

// ---------------------------------------------------------------------------------------------- saved passwords
const loginUri = s => (s instanceof Ci.nsIMsgIncomingServer ? (s.type == "nntp" ? s.rootFolder.QueryInterface(Ci.nsIMsgNewsFolder).urlForSignon : s.localStoreType + "://" + s.hostname) : s.type + "://" + s.serverURI.host);
const logins = s => { const u = loginUri(s); return Services.logins.searchLoginsAsync({ origin: u, httpRealm: u }).then(l => l.filter(x => s.type == "nntp" || x.username == s.username)); };
const DOTS = "\u0001\u0001\u0001\u0001\u0001\u0001\u0001\u0001";            // stands for "a password is saved"; never the password itself
async function savePassword(s, pw, keep) {
  if (pw === DOTS && keep) return;
  const old = await logins(s);
  for (const l of old) await Services.logins.removeLoginAsync(l);
  if (pw && pw !== DOTS) { try { s.password = pw; } catch (e) {} } else if (!keep) { try { s.password = ""; } catch (e) {} }
  if (keep && pw && prefs.getBoolPref("signon.rememberSignons", true)) { const l = Cc["@mozilla.org/login-manager/loginInfo;1"].createInstance(Ci.nsILoginInfo), u = loginUri(s); l.init(u, null, u, s.username, pw, "", ""); await Services.logins.addLoginAsync(l); }
}
const isOauth = s => s?.authMethod == A.OAuth2;
const spa = s => s && [A.NTLM, A.passwordEncrypted, A.secure].includes(s.authMethod);
const org = i => i.organization || "";
const warnPlain = h => ask(`Without a secure connection (SSL), your password and your mail are sent to ${h} in a form that other people on the network can read.\n\nDo you want to turn the secure connection off?`, { icon: "warning", def: 1 });

function general(kind) {
  return { name: "General", key: kind == "news" ? "a102" : "a105", art: { 2052: "acct-100-32", 4002: "acct-101-32" },
    init(p, sh) {
      const { s, i } = sh.o; p.set(2001, s.prettyName).set(2029, i?.fullName).set(2030, i && org(i)).set(2031, i?.email).set(2032, i?.replyTo).set(kind == "news" ? 2051 : 2018, !s.getBoolValue("oe_exclude"));
      p.on(2001, () => title(p.get(2001) + " Properties"));
    },
    check(p) {
      if (!p.get(2001).trim()) { msg("Please enter a friendly name. It cannot be empty.", TITLE); p.focus(2001); return false; }
      const { s } = p.sheet.o; if (AC.accounts.some(a => a.incomingServer != s && a.incomingServer?.key != s.key && a.incomingServer?.prettyName == p.get(2001).trim())) { msg("An account already exists with this name.\n\nPlease enter a unique friendly name.", TITLE); p.focus(2001); return false; }
      for (const [id, t] of [[2031, "The specified e-mail address does not appear to be valid, do you want to use it anyway?"], [2032, "The specified reply-to address does not appear to be valid, do you want to use it anyway?"]]) if (p.get(id).trim() && !/^\S+@\S+$/.test(p.get(id).trim()) && !/<\S+@\S+>$/.test(p.get(id)) && !ask(t, { ...TITLE, icon: "warning" })) { p.focus(id); return false; }
      return true;
    },
    apply(p) {
      const { s, i } = p.sheet.o; s.prettyName = p.get(2001).trim();
      if (i) { i.fullName = p.get(2029).trim(); i.organization = p.get(2030).trim(); i.email = p.get(2031).trim(); i.replyTo = p.get(2032).trim(); }
      const inc = p.get(kind == "news" ? 2051 : 2018);
      if (inc == s.getBoolValue("oe_exclude")) { s.setBoolValue("oe_exclude", !inc); s.doBiff = inc; s.setBoolValue("login_at_startup", inc); }
    } };
}
function mailServers() {
  return { name: "Servers", key: "a107",
    async init(p, sh) {
      const { s, o } = sh.o, T1 = s.type == "imap" ? "IMAP" : "POP3"; p.set(1025, T1).text(1026, `&Incoming mail (${T1}):`);
      p.set(1002, s.hostname).set(1003, o?.serverURI.host).set(2005, s.username).set(2004, spa(s)).set(3003, !!o && o.authMethod != A.none);
      const oa = isOauth(s), saved = oa ? [] : await logins(s);
      p.set(2006, saved.length ? DOTS : "").set(1065, saved.length > 0);
      if (oa) {       // the provider signs the user in on its own page; there is no password here to see or to change
        p.enable([2006, 2014, 1065, 2004], false);
        const b = px(el("button", "", p.el, { type: "button" }), X(166), Y(126), X(54), 23); setText(el("span", "", b), "Sign &Out..."); b.dataset.nodirty = "1"; b.classList.add("abs");
        b.addEventListener("click", () => { if (ask(`Outlook Express will forget its permission to use the account ${s.username}. The next time it needs the account, the sign-in page of the provider opens again.\n\nDo you want to continue?`, { def: 1 })) { try { s.forgetPassword(); o?.forgetPassword(); } catch (e) { OE.log("sign out " + e); } } });
      } else if (!prefs.getBoolPref("signon.rememberSignons", true)) p.enable(1065, false);
      if (!o) p.enable([1003, 3003, 3004], false);
      const up = () => p.enable(3004, !!o && p.get(3003)); p.on(3003, up); up();
      p.on(3004, () => { const r = child("accounts-outlogon", { smtp: o?.key, set: sh.out }); if (r.result) { sh.out = r.result; sh.setDirty(true); } });
      p.c[2006].el.addEventListener("focus", () => p.c[2006].el.select());
    },
    check(p) {
      const t = p.get(1025); if (!p.get(1002).trim()) { msg(`Please enter a valid ${t} server.`, TITLE); p.focus(1002); return false; }
      if (p.sheet.o.o && !p.get(1003).trim()) { msg("Please enter a valid SMTP server.", TITLE); p.focus(1003); return false; }
      if (!p.get(2005).trim()) { msg("Please enter your account name for logging onto this server.", TITLE); p.focus(2005); return false; }
      return true;
    },
    async apply(p, sh) {
      const { s, o } = sh.o, h = p.get(1002).trim(), u = p.get(2005).trim(), pw = p.get(2006), keep = p.get(1065);
      if (h != s.hostname) s.hostname = h; if (u != s.username) s.username = u;
      if (o instanceof Ci.nsISmtpServer && p.get(1003).trim() != o.hostname) o.hostname = p.get(1003).trim();
      if (!isOauth(s)) { if (p.get(2004) != !!spa(s)) s.authMethod = p.get(2004) ? A.passwordEncrypted : A.passwordCleartext; await savePassword(s, pw, keep); }
      if (o) {
        const need = p.get(3003), had = o.authMethod != A.none;
        if (!need && had) o.authMethod = A.none; else if (need && !had) { o.authMethod = isOauth(s) && OAuth2Providers.getHostnameDetails(o.serverURI.host, "smtp") ? A.OAuth2 : A.passwordCleartext; if (!sh.out) sh.out = { same: true }; }
        if (need && sh.out) {
          if (sh.out.same) { o.username = s.username; if (o.authMethod != A.OAuth2) o.authMethod = spa(s) ? A.passwordEncrypted : A.passwordCleartext; if (!isOauth(s) && pw && pw !== DOTS) await savePassword(o, pw, keep); }
          else { o.username = sh.out.user; if (o.authMethod != A.OAuth2) o.authMethod = sh.out.spa ? A.passwordEncrypted : A.passwordCleartext; if (o.authMethod != A.OAuth2) await savePassword(o, sh.out.pw, sh.out.keep); }
          sh.out = null;
        } else if (need && !isOauth(o) && pw && pw !== DOTS && o.username == s.username) await savePassword(o, pw, keep);
      }
    } };
}
export function outlogon(a) {
  const o = MailServices.outgoingServer.getServerByKey(a.smtp), c = a.set || {}; cap.help = true;
  const p = dialog("a112", { ok: () => { const same = p.get(2002); if (!same && !p.get(2005).trim()) { msg("Please enter your account name for logging onto this server.", TITLE); return false; } a.result = { same, user: p.get(2005).trim(), pw: p.get(2006), keep: p.get(1065), spa: p.get(2004) }; return true; } });
  const inc = AC.accounts.find(x => x.identities.some(i => i.smtpServerKey == a.smtp))?.incomingServer, same = c.same ?? (inc && o.username == inc.username);
  p.set(2002, same).set(2003, !same).set(2005, same ? "" : c.user ?? o.username).set(1065, c.keep ?? true).set(2004, c.spa ?? spa(o)).set(2006, c.pw ?? "");
  const up = () => { const on = p.get(2003), oa = isOauth(o); p.enable([2005, 2013], on); p.enable([2006, 2014, 1065, 2004], on && !oa); }; p.on([2002, 2003], up); up();
  if (!same && !isOauth(o) && c.pw === undefined) logins(o).then(l => { if (l.length) p.set(2006, DOTS); else p.set(1065, false); });
}
const connection = kind => ({ name: "Connection", key: "a117", art: { 4002: "acct-102-32" }, init(p) { p.c[1023].combo.list = ["Local Area Network"]; p.enable([1031, 1023, 1024, 1025], false); } });   // Thunderbird uses the network connection of the system
const certName = (i, k) => i.getCharAttribute(k + "_cert_name") || "";
function security() {
  return { name: "Security", key: "a113",
    init(p, sh) {
      const { i } = sh.o; p.c[2300].combo.list = ["Automatic (AES)"]; p.enable([2300, 4011], false);
      const cert = {}; sh.cert = cert;
      for (const [btn, ed, k, usage] of [[1041, 1042, "signing", 4], [2301, 2302, "encryption", 5]]) {
        p.set(ed, certName(i, k)); cert[k] = { name: certName(i, k), key: i.getCharAttribute(k + "_cert_dbkey") };
        p.on(btn, () => {
          let c = null, none = false;
          try { const cancel = {}; c = Cc["@mozilla.org/user_cert_picker;1"].createInstance(Ci.nsIUserCertPicker).pickByUsage(window, cert[k].name, usage, false, true, i.email, cancel); if (cancel.value) return; } catch (e) { none = true; }
          if (!c) { if (none || !c) msg("There are no digital IDs for this e-mail address on this computer.\n\nUse Tools, Options, Security, Digital IDs to import one.", TITLE); return; }
          cert[k] = { name: c.displayName, key: c.dbKey, changed: true }; p.set(ed, c.displayName); sh.setDirty(true);
        });
      }
    },
    apply(p, sh) { const { i } = sh.o; for (const k of ["signing", "encryption"]) { const c = sh.cert[k]; if (c.changed) { i.setCharAttribute(k + "_cert_name", c.name); i.setCharAttribute(k + "_cert_dbkey", c.key); } } } };
}
/** a check box "secure connection (SSL)" plus its port field. Turning it off asks first. */
function secure(p, chk, port, get, defs, host) {
  const d = get(); p.set(chk, d.sec != T.plain); p.set(port, d.port); let sec = d.sec;
  p.on(chk, () => {
    if (p.get(chk)) { sec = [defs.ssl, ...(defs.sslAlso || [])].includes(+p.get(port)) || +p.get(port) == defs.plain ? T.SSL : T.alwaysSTARTTLS; if (+p.get(port) == defs.plain) p.set(port, defs.ssl); }
    else { if (!warnPlain(host())) { p.set(chk, true); return; } sec = T.plain; if (+p.get(port) == defs.ssl) p.set(port, defs.plain); }
  });
  return { get isDef() { return p.get(chk) && +p.get(port) == defs.ssl; }, get sec() { return sec; }, reset() { sec = T.SSL; p.set(chk, true); p.set(port, defs.ssl); } };
}
const DEF = { imap: { ssl: 993, plain: 143 }, pop3: { ssl: 995, plain: 110 }, smtp: { ssl: 465, plain: 587 }, nntp: { ssl: 563, plain: 119 }, ldap: { ssl: 636, plain: 389 } };
function slider(p, id, out) {
  const STEPS = [30, 60, 90, 120, 150, 180, 210, 240, 270, 300], r = p.c[id].el; r.min = 0; r.max = 9; r.step = 1; const v = prefs.getIntPref("mailnews.tcptimeout", 100); r.value = STEPS.reduce((b, x, k) => (Math.abs(x - v) < Math.abs(STEPS[b] - v) ? k : b), 0);
  let secs = v; const show = () => { p.text(out, (secs % 60 || !secs ? secs + " seconds" : secs == 60 ? "1 minute" : secs / 60 + " minutes") + " (all accounts)", true); }; show();
  r.addEventListener("input", () => { secs = STEPS[r.value]; show(); }); return () => { if (secs != v) prefs.setIntPref("mailnews.tcptimeout", secs); };
}
/** settings Outlook Express never had: Thunderbird's own account settings page */
const more = (p, sh) => { const b = px(el("button", "abs", p.el, { type: "button" }), X(166), Y(197), X(54), 23); setText(el("span", "", b), "M&ore..."); b.dataset.nodirty = "1"; b.dataset.help = "Opens all account settings of the mail program behind Outlook Express, including those that Outlook Express 5 did not have."; b.addEventListener("click", () => { if (sh.dirty && !ask("Your changes on these pages have not been saved. Do you want to discard them?", { def: 1 })) return; sh.o.a.more = true; const w = own(window); w.MsgAccountManager?.(null, sh.o.s); close(); }); };
function mailAdvanced() {
  return { name: "Advanced", key: "a106",
    init(p, sh) {
      const { s, o } = sh.o, T1 = s.type == "imap" ? "IMAP" : "POP3"; p.text(1026, `&Incoming mail (${T1}):`);
      sh.sIn = secure(p, 2026, 2037, () => ({ sec: s.socketType, port: s.port }), DEF[s.type], () => s.hostname);
      if (o instanceof Ci.nsISmtpServer) sh.sOut = secure(p, 2027, 2036, () => ({ sec: o.socketType, port: o.port > 0 ? o.port : 587 }), DEF.smtp, () => o.hostname); else p.enable([2036, 2027], false);
      p.on(2038, () => { sh.sIn.reset(); sh.sOut?.reset(); sh.setDirty(true); du(); }); const du = () => p.enable(2038, !sh.sIn.isDef || !!(sh.sOut && !sh.sOut.isDef)); for (const t of ["input", "change"]) p.el.addEventListener(t, du); du(); sh.timeout = slider(p, 2009, 2010);
      p.set(2034, "60"); p.enable([2033, 2034, 2047], false);          // splitting large messages (message/partial) no longer exists
      const pop = s.type == "pop3"; p.show([4006, 4007, 1012, 1013, 1014, 1015, 2039, 1016], pop); if (!pop) more(p, sh); else { const b = more(p, sh); void b; p.el.lastChild.style.top = Y(159) - 3 + "px"; }
      if (pop) {
        p.c[1014].spin.min = 1; p.c[1014].spin.max = 100; p.set(1012, s.getBoolValue("leave_on_server")).set(1013, s.getBoolValue("delete_by_age_from_server")).set(1014, s.getIntValue("num_days_to_leave_on_server") || 5).set(1016, s.getBoolValue("delete_mail_left_on_server"));
        const up = () => { const l = p.get(1012); p.enable([1013, 1016], l); p.enable([1014, 2039], l && p.get(1013)); }; p.on([1012, 1013], up); up();
      }
    },
    check(p, sh) { for (const id of [2037, ...(sh.sOut ? [2036] : [])]) if (!(+p.get(id) > 0 && +p.get(id) < 65536)) { msg("Please enter a port number greater than zero.", TITLE); p.focus(id); return false; }
      if (sh.o.s.type == "pop3" && p.get(1013) && !(+p.get(1014) >= 1 && +p.get(1014) <= 100)) { msg("Please enter a removal time between 1 and 100 days.", TITLE); p.focus(1014); return false; } return true; },
    apply(p, sh) {
      const { s, o } = sh.o; if (s.port != +p.get(2037)) s.port = +p.get(2037); if (s.socketType != sh.sIn.sec) s.socketType = sh.sIn.sec;
      if (sh.sOut) { if (o.port != +p.get(2036)) o.port = +p.get(2036); if (o.socketType != sh.sOut.sec) o.socketType = sh.sOut.sec; } sh.timeout();
      if (s.type == "pop3") { s.setBoolValue("leave_on_server", p.get(1012)); s.setBoolValue("delete_by_age_from_server", p.get(1012) && p.get(1013)); s.setIntValue("num_days_to_leave_on_server", +p.get(1014)); s.setBoolValue("delete_mail_left_on_server", p.get(1012) && p.get(1016)); }
    } };
}
function imap() {
  const rel = (s, u) => { const b = s.serverURI + "/"; return u?.startsWith(b) ? decodeURIComponent(u.slice(b.length)) : ""; };
  return { name: "IMAP", key: "a116",
    init(p, sh) {
      const { s, i } = sh.o; s.QueryInterface(Ci.nsIImapIncomingServer); p.set(1029, s.serverDirectory).set(1043, s.getBoolValue("check_all_folders_for_new") || prefs.getBoolPref("mail.server.default.check_all_folders_for_new", false));
      const f = rel(s, i?.fccFolderURI), d = rel(s, i?.draftsFolderURI); p.set(1053, !!(f || d)).set(1055, f || "Sent Items").set(1057, d || "Drafts"); sh.sp = { f, d };
      const up = () => p.enable([1054, 1055, 1056, 1057], p.get(1053)); p.on(1053, up); up();
    },
    check(p) { if (p.get(1053)) { const a = p.get(1055).trim(), b = p.get(1057).trim(); if (!a || !b) { msg("Please enter a non-blank path for your special folder.", TITLE); return false; } if (/^inbox$/i.test(a) || /^inbox$/i.test(b)) { msg("The folder name 'Inbox' is reserved. Please select a different name for your special folder.", TITLE); return false; } if (a == b) { msg("Please select unique names for your special folders.", TITLE); return false; } } return true; },
    apply(p, sh) {
      const { s, i } = sh.o; if (s.serverDirectory != p.get(1029)) s.serverDirectory = p.get(1029); s.setBoolValue("check_all_folders_for_new", p.get(1043)); if (!i) return;
      const on = p.get(1053), enc = x => x.trim().split("/").map(encodeURIComponent).join("/"), loc = AC.localFoldersServer.serverURI + "/", f = p.get(1055).trim(), d = p.get(1057).trim();
      if (on) { if (f != sh.sp.f) { i.fccFolderURI = s.serverURI + "/" + enc(f); i.fccFolderPickerMode = 1; } if (d != sh.sp.d) { i.draftsFolderURI = s.serverURI + "/" + enc(d); i.draftsFolderPickerMode = 1; } sh.sp = { f, d }; }
      else if (sh.sp.f || sh.sp.d) { i.fccFolderURI = loc + "Sent"; i.draftsFolderURI = loc + "Drafts"; i.fccFolderPickerMode = i.draftsFolderPickerMode = 1; sh.sp = { f: "", d: "" }; }
    } };
}
const saveAcc = () => AC.saveAccountInfo();
export async function mailprops(a) {
  const acc = AC.getAccount(a.key), s = acc.incomingServer, i = acc.defaultIdentity, o = i && (MailServices.outgoingServer.getServerByKey(i.smtpServerKey) || MailServices.outgoingServer.defaultServer); cap.help = true;
  const sh = new Sheet({ a, title: s.prettyName + " Properties", w: 227, h: 215, s, i, o, applied: saveAcc, pages: [general("mail"), mailServers(), connection(), ...(i ? [security()] : []), mailAdvanced(), ...(s.type == "imap" ? [imap()] : [])] });
  await sh.open(a.page || 0); a.sheet = sh;
}
export async function newsprops(a) {
  const acc = AC.getAccount(a.key), s = acc.incomingServer, i = acc.defaultIdentity, n = s.QueryInterface(Ci.nsINntpIncomingServer); cap.help = true;
  const server = { name: "Server", key: "a108",
    async init(p) { const l = await logins(s); p.set(2012, s.hostname).set(1008, n.pushAuth || l.length > 0).set(2005, l[0]?.username || "").set(2006, l.length ? DOTS : "").set(1065, l.length > 0); p.user = l[0]?.username;
      const up = () => { p.enable([2013, 2005, 2014, 2006, 1065], p.get(1008)); }; p.on(1008, up); up(); p.enable(2004, false); },
    check(p) { if (!p.get(2012).trim()) { msg("Please enter a valid NNTP server.", TITLE); p.focus(2012); return false; } if (p.get(1008) && !p.get(2005).trim()) { msg("Please enter your account name for logging onto this server.", TITLE); p.focus(2005); return false; } return true; },
    async apply(p) {
      if (p.get(2012).trim() != s.hostname) s.hostname = p.get(2012).trim(); n.pushAuth = p.get(1008); const u = p.get(2005).trim(), pw = p.get(2006);
      if (!p.get(1008)) { for (const l of await logins(s)) await Services.logins.removeLoginAsync(l); return; }
      if (pw === DOTS && p.get(1065) && u == p.user) return; const old = await logins(s), real = pw === DOTS ? old[0]?.password : pw; for (const l of old) await Services.logins.removeLoginAsync(l);
      if (p.get(1065) && real) { const l = Cc["@mozilla.org/login-manager/loginInfo;1"].createInstance(Ci.nsILoginInfo), o = loginUri(s); l.init(o, null, o, u, real, "", ""); await Services.logins.addLoginAsync(l); }
    } };
  const adv = { name: "Advanced", key: "a103",
    init(p, sh) { sh.sIn = secure(p, 2008, 2007, () => ({ sec: s.socketType, port: s.port }), DEF.nntp, () => s.hostname); p.on(2038, () => { sh.sIn.reset(); sh.setDirty(true); du(); }); const du = () => p.enable(2038, !sh.sIn.isDef); for (const t of ["input", "change"]) p.el.addEventListener(t, du); du(); sh.timeout = slider(p, 2009, 2010); p.set(2034, "60"); p.enable([2011, 2033, 2034, 2047], false);
      const ownf = s.getBoolValue("oe_own_format"); p.set(1062, ownf).set(1063, !!i?.composeHtml).set(1064, !i?.composeHtml); const up = () => p.enable([1063, 1064], p.get(1062)); p.on(1062, up); up(); more(p, sh); },
    check(p) { if (!(+p.get(2007) > 0 && +p.get(2007) < 65536)) { msg("Please enter a port number greater than zero.", TITLE); p.focus(2007); return false; } return true; },
    apply(p, sh) { s.port = +p.get(2007); s.socketType = sh.sIn.sec; sh.timeout(); s.setBoolValue("oe_own_format", p.get(1062)); if (i) i.composeHtml = p.get(1062) ? p.get(1063) : prefs.getBoolPref("paneless.oe.newsHtml", false); } };
  const sh = new Sheet({ a, title: s.prettyName + " Properties", w: 227, h: 215, s, i, applied: saveAcc, pages: [general("news"), server, connection(), adv] }); await sh.open(a.page || 0); a.sheet = sh;
}
export async function dirprops(a) {
  const d = MailServices.ab.getDirectoryFromId(a.key).QueryInterface(Ci.nsIAbLDAPDirectory), url = () => d.lDAPURL.QueryInterface(Ci.nsILDAPURL); cap.help = true; const u = url(), st = { host: u.host, port: u.port, ssl: u.scheme == "ldaps", base: u.dn };
  const gen = { name: "General", key: "a109", art: { 4002: "acct-103-32" },
    init(p) { p.set(1009, d.dirName).set(1007, st.host).set(1008, !!d.authDn).set(2005, d.authDn); const up = () => p.enable([2013, 2005], p.get(1008)); p.on(1008, up); up(); p.enable([2014, 2006, 2004], false); p.set(1030, prefs.getBoolPref("ldap_2.autoComplete.useDirectory", false) && prefs.getCharPref("ldap_2.autoComplete.directoryServer", "") == a.key); },
    check(p) { if (!p.get(1009).trim()) { msg("Please enter a friendly name. It cannot be empty.", TITLE); return false; } if (!p.get(1007).trim()) { msg("Please enter a valid LDAP server.", TITLE); return false; } return true; },
    apply(p) { d.dirName = p.get(1009).trim(); st.host = p.get(1007).trim(); d.authDn = p.get(1008) ? p.get(2005).trim() : ""; const on = p.get(1030), was = prefs.getCharPref("ldap_2.autoComplete.directoryServer", "") == a.key; if (on) { prefs.setBoolPref("ldap_2.autoComplete.useDirectory", true); prefs.setCharPref("ldap_2.autoComplete.directoryServer", a.key); } else if (was) prefs.setBoolPref("ldap_2.autoComplete.useDirectory", false); } };
  const adv = { name: "Advanced", key: "a110",
    init(p, sh) { sh.sIn = secure(p, 2008, 2045, () => ({ sec: st.ssl ? T.SSL : T.plain, port: st.port }), DEF.ldap, () => st.host); p.on(2038, () => { sh.sIn.reset(); sh.setDirty(true); du(); }); const du = () => p.enable(2038, !sh.sIn.isDef); for (const t of ["input", "change"]) p.el.addEventListener(t, du); du(); p.set(1033, st.base).set(1032, d.maxHits || 100); p.c[1032].spin.min = 1; p.c[1032].spin.max = 9999; p.c[2009].el.disabled = true; p.text(2010, "1 minute"); p.set(1050, true); p.enable([1050, 2009, 2010], false); },
    check(p) { if (!(+p.get(1032) >= 1 && +p.get(1032) <= 9999)) { msg("Please enter a maximum number of matches to return between 1 and 9999.", TITLE); return false; } return true; },
    apply(p, sh) { st.port = +p.get(2045); st.ssl = sh.sIn.sec != T.plain; st.base = p.get(1033).trim(); d.maxHits = +p.get(1032); } };
  const sh = new Sheet({ a, title: d.dirName + " Properties", w: 227, h: 215, pages: [gen, adv], applied: () => { d.lDAPURL = Services.io.newURI(`${st.ssl ? "ldaps" : "ldap"}://${st.host}:${st.port}/${encodeURIComponent(st.base)}??sub?(objectclass=*)`).QueryInterface(Ci.nsILDAPURL); } }); await sh.open(0); a.sheet = sh;
}
