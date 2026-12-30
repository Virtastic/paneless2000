// Internet Connection Wizard for mail, news and directory accounts (OE 5: Tools > Accounts > Add).
// It only collects what the old wizard asked for. Finding the settings, signing in and creating the account is done by
// Thunderbird's own code: FetchConfig / GuessConfig, ConfigVerifier, CreateInBackend, OAuth2Module.
//  - providers with their own sign-in (OAuth2: Google, Microsoft, Yahoo...) never get a password page. Thunderbird opens the
//    provider's page; this wizard never sees, asks for or stores that password.
//  - other providers: the password goes to Thunderbird's password store, and only if "Remember password" is on.
import { OE, MailServices, Wizard, arg, child, msg, ask, focusFirst, el, px, ui, prefs, close } from "chrome://paneless-oe/content/dialogs/engine.mjs";
const { AccountConfig } = ChromeUtils.importESModule("resource:///modules/accountcreation/AccountConfig.sys.mjs");
const { FetchConfig } = ChromeUtils.importESModule("resource:///modules/accountcreation/FetchConfig.sys.mjs");
const { GuessConfig } = ChromeUtils.importESModule("resource:///modules/accountcreation/GuessConfig.sys.mjs");
const { ConfigVerifier } = ChromeUtils.importESModule("resource:///modules/accountcreation/ConfigVerifier.sys.mjs");
const { CreateInBackend } = ChromeUtils.importESModule("resource:///modules/accountcreation/CreateInBackend.sys.mjs");
const { OAuth2Providers } = ChromeUtils.importESModule("resource:///modules/OAuth2Providers.sys.mjs");
const A = Ci.nsMsgAuthMethod, T = Ci.nsMsgSocketType, TITLE = "Internet Connection Wizard";
const EXIT = "The new Internet account has not been created yet.\n\nAre you sure you want to exit the wizard?";
const S1 = { title: TITLE };
const validMail = s => /^[^\s@"<>,;]+@[^\s@.]+(\.[^\s@.]+)+$/.test(s) || /^[^\s@]+@localhost$/.test(s);
const validHost = s => /^[a-z0-9]([a-z0-9._-]*[a-z0-9])?$/i.test(s) || /^\[?[0-9a-f:]+\]?$/i.test(s);

/** Providers whose settings are the same for everyone, so that they work even when the settings directory cannot be reached.
 *  Host, port and security only; how to sign in is decided by Thunderbird's own provider list (OAuth2Providers). */
const KNOWN = [
  [["gmail.com", "googlemail.com"], "Google", ["imap", "imap.gmail.com", 993, T.SSL], ["pop3", "pop.gmail.com", 995, T.SSL], ["smtp.gmail.com", 465, T.SSL]],
  [["outlook.com", "hotmail.com", "live.com", "msn.com", "hotmail.co.uk", "live.co.uk"], "Microsoft", ["imap", "outlook.office365.com", 993, T.SSL], ["pop3", "outlook.office365.com", 995, T.SSL], ["smtp-mail.outlook.com", 587, T.alwaysSTARTTLS]],
  [["yahoo.com", "ymail.com", "rocketmail.com", "yahoo.co.uk"], "Yahoo!", ["imap", "imap.mail.yahoo.com", 993, T.SSL], ["pop3", "pop.mail.yahoo.com", 995, T.SSL], ["smtp.mail.yahoo.com", 465, T.SSL]],
  [["aol.com"], "AOL", ["imap", "imap.aol.com", 993, T.SSL], ["pop3", "pop.aol.com", 995, T.SSL], ["smtp.aol.com", 465, T.SSL]],
];
const oauth = (host, type) => { try { return OAuth2Providers.getHostnameDetails(host, type); } catch (e) { return null; } };
function known(domain) {
  const k = KNOWN.find(e => e[0].includes(domain)); if (!k) return null;
  const c = new AccountConfig(), inc = a => Object.assign(c.createNewIncoming(), { type: a[0], hostname: a[1], port: a[2], socketType: a[3], username: "%EMAILADDRESS%", auth: A.OAuth2, authAlternatives: [] });
  if (!oauth(k[2][1], "imap") || !oauth(k[4][0], "smtp")) return null;        // Thunderbird no longer knows this provider: look it up
  c.incoming = inc(k[2]); if (oauth(k[3][1], "pop3")) c.incomingAlternatives = [inc(k[3])];
  Object.assign(c.outgoing, { type: "smtp", hostname: k[4][0], port: k[4][1], socketType: k[4][2], username: "%EMAILADDRESS%", auth: A.OAuth2, authAlternatives: [] });
  c.displayName = k[1]; c.id = domain; c.source = AccountConfig.kSourceXML; c.subSource = "paneless"; return c;
}
/** Thunderbird's lookups in its own order of preference: settings on this disk, the provider's autoconfig, Mozilla's settings
 *  directory, the domain's mail exchanger (this finds Google Workspace and Microsoft 365 domains). Nothing but the address is used. */
async function lookup(domain, email, signal) {
  const jobs = [FetchConfig.fromDisk(domain, signal), FetchConfig.fromISP(domain, email, signal), FetchConfig.fromDB(domain, signal), FetchConfig.forMX(domain, email, signal)];
  jobs.forEach(j => j.catch(() => {}));
  const late = new Promise(r => setTimeout(r, 20000));
  for (const j of jobs) { const c = await Promise.race([j, late]).catch(() => null); if (c?.incoming?.hostname) return c; }
  return null;
}
const usable = c => ["imap", "pop3"].includes(c?.type) && c.hostname;

/** the servers that ask the provider itself to sign the user in */
const providerName = host => { const d = oauth(host, "imap") || oauth(host, "smtp"); const h = (Array.isArray(d) ? d[0] : d?.issuer) || host; return /google/.test(h) ? "Google" : /microsoft|live\.com|outlook/.test(h) ? "Microsoft" : /yahoo/.test(h) ? "Yahoo!" : /aol/.test(h) ? "AOL" : h; };

export async function main(a) {
  const type = a.type || "mail", st = { name: "", email: "", cfg: null, manual: true, contacts: false }; let abort = null, busy = false;
  const def = (() => { try { return MailServices.accounts.defaultAccount?.defaultIdentity || [...MailServices.accounts.allIdentities][0]; } catch (e) { return null; } })();
  const W = new Wizard({ title: TITLE, cancel: () => {
    if (busy) { abort?.abort(new DOMException("cancelled", "AbortError")); return false; }
    return ask(EXIT, S1);
  } });
  window.addEventListener("close", ev => { if (!W.done) { ev.preventDefault(); ui.cancel(); } });
  window.addEventListener("unload", () => { abort?.abort(); a.onclosed?.(a); });
  const status = el("div", "st", document.body); status.classList.add("abs"); px(status, 42, W.lineY - 34, 412, 26); status.hidden = true;
  const say = t => { status.textContent = t || ""; status.hidden = !t; };
  const working = (on, text) => { busy = on; W.busy(on); say(on ? text : ""); if (!on) abort = null; else abort = new AbortController(); return abort; };
  const namePage = (id, key, next) => W.add(id, key, "Your Name", {
    shown: p => { if (!p.get(2186)) p.set(2186, st.name || def?.fullName || ""); },
    next: p => { st.name = p.get(2186).trim(); if (!st.name) { msg("Please enter your name.", S1); p.focus(2186); return false; } return next; },
  });

  // ------------------------------------------------------------------------------------------------ mail
  if (type == "mail") {
    namePage("name", "a2207", "email");
    W.add("email", "a2208", "Internet E-mail Address", { hide: [2200, 2201, 2202], next: async p => {
      const em = p.get(2187).trim(); if (!validMail(em)) { msg("Please enter a valid e-mail address.", S1); p.focus(2187); return false; }
      if (st.email == em && st.cfg) return "servers";
      const domain = em.split("@").pop().toLowerCase(); st.email = em; st.cfg = null; st.touched = false;
      st.cfg = known(domain);
      if (!st.cfg && a.lookup !== false) {
        const ab = working(true, `Looking for the settings of ${domain}...`);
        try { st.cfg = await lookup(domain, em, ab.signal); } catch (e) { OE.log("icw lookup: " + e); }
        const stop = ab.signal.aborted; working(false);
        if (stop) return false;
      }
      if (st.cfg) {
        const all = [st.cfg.incoming, ...st.cfg.incomingAlternatives].filter(usable);
        if (!all.length) st.cfg = null; else { AccountConfig.replaceVariables(st.cfg, st.name, em, ""); st.ways = all; }
      }
      return "servers";
    } });
    W.add("servers", "a2209", "E-mail Server Names", { hide: [2227, 2228], shown: (p, back) => {
      p.text(2289, "&Incoming mail (POP3 or IMAP) server:");
      p.c[2226].combo.list = [["pop3", "POP3"], ["imap", "IMAP"]];
      const pick = t => st.ways?.find(w => w.type == t);
      const fill = t => { const w = pick(t); p.set(2188, w ? w.hostname : ""); };
      p.on(2226, t => { if (st.cfg && !p.edited) fill(t); });
      p.on(2188, () => { p.edited = true; }); p.on(2190, () => { p.edited = true; });
      if (st.cfg) {
        if (st.shownFor != st.email) { p.edited = false; p.set(2226, st.ways[0].type); fill(st.ways[0].type); p.set(2190, st.cfg.outgoing?.hostname || ""); } else p.set(2226, st.type);
        say("");
      } else if (st.shownFor != st.email) { p.edited = false; p.set(2226, "pop3"); p.set(2188, ""); p.set(2190, ""); }
      else p.set(2226, st.type);
      st.shownFor = st.email;
    }, next: p => {
      const t = st.type = p.get(2226), inh = p.get(2188).trim().toLowerCase(), outh = p.get(2190).trim().toLowerCase();
      if (!inh) { msg(`Please enter a valid ${t.toUpperCase()} server.`, S1); p.focus(2188); return false; }
      if (!outh) { msg("Please enter a valid SMTP server.", S1); p.focus(2190); return false; }
      if (!validHost(inh) && !ask(`The specified ${t.toUpperCase()} server does not appear to be a valid server name, do you want to use it anyway?`, { ...S1, icon: "warning" })) { p.focus(2188); return false; }
      if (!validHost(outh) && !ask("The specified SMTP server does not appear to be a valid server name, do you want to use it anyway?", { ...S1, icon: "warning" })) { p.focus(2190); return false; }
      // the found settings are used as they are when the user kept the found servers
      const w = st.ways?.find(x => x.type == t && x.hostname.toLowerCase() == inh), same = st.cfg?.outgoing?.hostname?.toLowerCase() == outh, c = new AccountConfig();
      c.identity.realname = st.name; c.identity.emailAddress = st.email; c.displayName = st.cfg?.displayName || inh; c.source = w && same ? AccountConfig.kSourceXML : AccountConfig.kSourceUser;
      c.incoming = w ? { ...w } : Object.assign(c.createNewIncoming(), { type: t, hostname: inh, username: "", authAlternatives: [] });
      c.outgoing = same ? { ...st.cfg.outgoing } : Object.assign(c.createNewOutgoing(), { type: "smtp", hostname: outh, username: "", authAlternatives: [] });
      c.outgoing.addThisServer = true;
      if (!w && oauth(inh, t)) Object.assign(c.incoming, { port: t == "imap" ? 993 : 995, socketType: T.SSL, auth: A.OAuth2, username: st.email });
      if (!same && oauth(outh, "smtp")) Object.assign(c.outgoing, { port: 465, socketType: T.SSL, auth: A.OAuth2, username: st.email });
      // several ways to log on are offered by some providers: their own sign-in page is preferred where Thunderbird supports it
      for (const s of [c.incoming, c.outgoing]) if (s.auth != A.OAuth2 && s.authAlternatives?.includes(A.OAuth2) && oauth(s.hostname, s.type)) s.auth = A.OAuth2;
      st.c = c; st.need = { inc: !(w && w.port), out: !(same && st.cfg.outgoing.port) };
      if (c.incoming.auth == A.OAuth2) st.need.inc = false; if (c.outgoing.auth == A.OAuth2) st.need.out = false;
      st.oauth = c.incoming.auth == A.OAuth2 && [A.OAuth2, A.none].includes(c.outgoing.auth) ? providerName(c.incoming.hostname) : "";
      return st.oauth ? "done" : "logon";
    } });
    W.add("logon", "a2210", "Internet Mail Logon", { hide: [2257], text: { 2250: "If your Internet service provider requires you to use Secure Password Authentication (SPA) to access your mail account, select the 'Log On Using Secure Password Authentication (SPA)' check box." },
      shown: p => { if (st.logonFor != st.email) { p.set(2110, st.c.incoming.username && st.c.incoming.username != "" ? st.c.incoming.username : st.email.split("@")[0]); p.set(2111, ""); p.set(1065, true); st.logonFor = st.email; } if (!prefs.getBoolPref("signon.rememberSignons", true)) { p.set(1065, false); p.enable(1065, false); } },
      next: p => { st.user = p.get(2110).trim(); st.pw = p.get(2111); st.remember = p.get(1065); st.spa = p.get(2253); if (!st.user) { msg("Please enter your account name for logging onto this server.", S1); p.focus(2110); return false; } return "done"; } });
    const done = W.add("done", "a2240", "Congratulations", { last: true, text: { 2280: "You have successfully entered all of the information required to set up your account." }, shown: p => {
      p.text(2281, st.oauth ? `To save these settings, click Finish.\n\n${st.oauth} asks you to sign in on its own Web page, which opens next. Type your password only on that page. Outlook Express does not store it.` : "To save these settings, click Finish.", true);
      gc.hidden = !st.oauth || !OE.has("google.contacts") || !onlineContacts(st.c.incoming.hostname); gt.textContent = `Also use my ${st.oauth} contacts in the Address Book`;
    }, next: () => finishMail() });
    const gc = el("label", "ck", done.el); px(gc, 32, 118, 420, 16); const gi = el("input", "", gc, { type: "checkbox" }); const gt = el("span", "", gc); gc.hidden = true;
    gi.addEventListener("change", () => { st.contacts = gi.checked; });
    await W.show("name");
  }

  async function finishMail() {
    const c = st.c.copy ? st.c.copy() : st.c; const inc = c.incoming, out = c.outgoing;
    if (!st.oauth) {
      if (inc.auth != A.OAuth2) { inc.username = st.user; inc.password = st.pw; }
      if (![A.none, A.OAuth2].includes(out.auth)) { out.username = st.user; out.password = st.pw; }
      c.rememberPassword = st.remember && !!st.pw;
    } else { inc.password = out.password = ""; c.rememberPassword = false; }
    const ab = working(true, "Connecting to " + inc.hostname + "...");
    try {
      // 1. servers typed by hand: find port and encryption, encrypted ways first (Thunderbird's own probing)
      for (const [side, need] of [["incoming", st.need.inc], ["outgoing", st.need.out]]) {
        if (!need) continue;
        const s = c[side]; say("Looking for a secure connection to " + s.hostname + "...");
        if (!await probe(s, side, ab.signal)) {
          if (ab.signal.aborted) throw ab.signal.reason;
          const enc = side == "incoming" ? { port: s.type == "imap" ? 993 : 995, socketType: T.SSL } : { port: 465, socketType: T.SSL };
          if (!ask(`Outlook Express could not reach the server '${s.hostname}'.\n\nDo you want to save the account anyway? A secure connection (SSL) will be used; you can change this later in the properties of the account.`, { ...S1, icon: "warning" })) { working(false); await W.show("servers"); return false; }
          Object.assign(s, enc); if (!s.auth) s.auth = A.passwordCleartext; st.skipVerify = true;
        }
        if (side == "outgoing" && s.auth != A.none && !s.username) { s.username = st.user; s.password = st.pw; }
        if (s.auth == A.OAuth2 && !oauth(s.hostname, s.type)) s.auth = A.passwordCleartext;
      }
      if (st.spa && !st.oauth) { for (const s of [inc, out]) if (![A.none, A.OAuth2].includes(s.auth)) s.auth = s.authAlternatives?.includes(A.NTLM) || s.auth == A.NTLM ? A.NTLM : A.passwordEncrypted; }
      // 2. plain warning before anything goes out unencrypted
      const plain = [inc, out].filter(s => s.socketType == T.plain).map(s => s.hostname);
      if (plain.length && !ask(`The connection to ${[...new Set(plain)].join(" and ")} is not encrypted.\n\nYour password and your mail will be sent in a form that other people on the network can read. Use this only if you trust the network and your Internet service provider offers nothing better.\n\nDo you want to continue?`, { ...S1, icon: "warning", def: 1 })) { working(false); return false; }
      // 3. outgoing server already known?
      const ex = CreateInBackend.checkOutgoingServerAlreadyExists(c); if (ex) { out.addThisServer = false; out.existingServerKey = ex.key; }
      if (CreateInBackend.checkIncomingServerAlreadyExists(c)) { working(false); msg(`There is already an account for ${inc.username} on ${inc.hostname}.`, S1); return false; }
      // 4. sign in for real, with Thunderbird's verifier
      if (!st.skipVerify) {
        say(st.oauth ? `Waiting for you to sign in to ${st.oauth}. Finish signing in on the page that opened, then come back here.` : "Logging on to " + inc.hostname + "...");
        const v = new ConfigVerifier(msgWin(), ab.signal), inside = st.oauth && !hasBrowser();
        // Thunderbird opens most sign-in pages in the default Web browser. Without one, its own sign-in window is used (its own setting).
        if (inside) prefs.setBoolPref("mailnews.oauth.useExternalBrowser", false);
        try { const r = await v.verifyConfig(c, c.source != AccountConfig.kSourceXML); if (r) { inc.username = r.incoming.username; inc.auth = r.incoming.auth; } }
        catch (e) {
          v.cleanup(); if (ab.signal.aborted) throw ab.signal.reason;
          OE.log("icw verify: " + e); working(false);
          if (st.oauth) {
            const n = OE.messageBox(window, { ...S1, icon: "warning", text: `The sign-in to ${st.oauth} was not completed, so the account has not been created.\n\nDo you want to try again?`, buttons: ["&Yes", "&No"], def: 0 });
            return n === 0 ? await finishMail() : false;
          }
          const n = OE.messageBox(window, { ...S1, icon: "warning", text: `Outlook Express could not log on to ${inc.hostname}.\n\n${String(e.message || "").trim()}\n\nDo you want to go back and correct the account name or password?\nClick No to save the account as it is.`, buttons: ["&Yes", "&No", "Cancel"], def: 0 });
          if (n !== 1) { if (n === 0) await W.show("logon"); return false; }
          working(true, "Saving the account...");
        } finally { if (inside) prefs.clearUserPref("mailnews.oauth.useExternalBrowser"); }
      }
      if (ab.signal.aborted) throw ab.signal.reason;
      if (out.auth != A.none && out.auth != A.OAuth2 && !st.oauth) { out.username ||= inc.username; }
      // 5. create it
      const acc = await CreateInBackend.createAccountInBackend(c);
      try { nameLikeOE(acc); if (MailServices.accounts.accounts.filter(x => x.incomingServer?.type != "none").length == 1) MailServices.accounts.defaultAccount = acc; } catch (e) { OE.log("icw name: " + e); }
      a.result = acc.key;
      try { acc.incomingServer.getNewMessages(acc.incomingServer.rootFolder, msgWin(), null); } catch (e) { OE.log("icw first check: " + e); }
      added(acc);
      if (st.contacts) { try { OE.run("google.contacts", a.owner || window.opener || window, { email: inc.username || st.email, host: inc.hostname, ask: false }); } catch (e) { OE.log("icw contacts: " + e); } }
      busy = false; return true;
    } catch (e) {
      working(false);
      if (ab.signal.aborted) return false;
      OE.log("icw: " + e + "\n" + e.stack);
      if (OE.messageBox(window, { ...S1, icon: "error", text: `The account could not be created.\n\n${e.message || e}\n\nDo you want to use the other account setup window instead?`, buttons: ["&Yes", "&No"], def: 0 }) === 0) { a.fallback = true; a.onfail?.(e); W.done = true; close(); }
      return false;
    }
  }
  /** port, encryption and logon method of one server */
  async function probe(s, side, signal) {
    const c = new AccountConfig(); c.incoming.type = s.type; c.incoming.hostname = side == "incoming" ? s.hostname : ""; c.outgoing.hostname = side == "outgoing" ? s.hostname : "";
    c.identity.emailAddress = st.email; c.incoming.username = c.outgoing.username = st.user;
    try {
      const r = await GuessConfig.guessConfig(s.hostname, () => {}, c, side, signal), f = side == "incoming" ? r.incoming : r.outgoing;
      if (!f.port || f.port < 0) return false;
      Object.assign(s, { port: f.port, socketType: f.socketType, auth: f.auth || A.passwordCleartext, authAlternatives: f.authAlternatives || [] }); return true;
    } catch (e) { OE.log(`icw probe ${side} ${s.hostname}: ${e}`); return false; }
  }

  // ------------------------------------------------------------------------------------------------ news
  if (type == "news") {
    namePage("name", "a2224", "email");
    W.add("email", "a2225", "Internet News E-mail Address", { shown: p => { if (!p.get(2187)) p.set(2187, st.email || def?.email || ""); }, next: p => { st.email = p.get(2187).trim(); if (!validMail(st.email)) { msg("Please enter a valid e-mail address.", S1); p.focus(2187); return false; } return "server"; } });
    W.add("server", "a2226", "Internet News Server Name", { next: p => {
      st.host = p.get(2188).trim().toLowerCase(); st.login = p.get(2195);
      if (!st.host) { msg("Please enter a valid NNTP server.", S1); p.focus(2188); return false; }
      if (!validHost(st.host) && !ask("The specified NNTP server does not appear to be a valid server name, do you want to use it anyway?", { ...S1, icon: "warning" })) { p.focus(2188); return false; }
      return st.login ? "logon" : "done"; } });
    W.add("logon", "a2231", "Internet News Server Logon", { hide: [2253], text: { 2250: "", [-1]: undefined }, shown: p => { p.anon[0] && (p.anon[0].el.textContent = "Type the news (NNTP) account name and password your Internet service provider has given you."); },
      next: p => { st.user = p.get(2110).trim(); st.pw = p.get(2111); if (!st.user) { msg("Please enter your account name for logging onto this server.", S1); p.focus(2110); return false; } return "done"; } });
    W.add("done", "a2240", "Congratulations", { last: true, text: { 2280: "You have successfully entered all of the information required to set up your account.", 2281: "To save these settings, click Finish." }, next: () => finishNews() });
    await W.show("name");
  }
  async function finishNews() {
    if (MailServices.accounts.findServer("", st.host, "nntp") || MailServices.accounts.accounts.some(x => x.incomingServer?.type == "nntp" && x.incomingServer.hostname == st.host)) { msg(`There is already an account for the news server ${st.host}.`, S1); return false; }
    const ab = working(true, "Connecting to " + st.host + "...");
    let port = 563, sec = T.SSL;
    try {
      if (!await reach(st.host, a.ports?.[0] || 563, true)) { if (await reach(st.host, a.ports?.[1] || 119, false)) { port = a.ports?.[1] || 119; sec = T.plain; } else { port = 0; } } else port = a.ports?.[0] || 563;
      if (ab.signal.aborted) { working(false); return false; }
      if (!port) { if (!ask(`Outlook Express could not reach the server '${st.host}'.\n\nDo you want to save the account anyway?`, { ...S1, icon: "warning" })) { working(false); return false; } port = st.login ? 563 : 119; sec = st.login ? T.SSL : T.plain; }
      else if (sec == T.plain && !ask(`The connection to ${st.host} is not encrypted.\n\n${st.login ? "Your password will be sent in a form that other people on the network can read." : "Other people on the network can see which newsgroups and messages you read. No password is sent."}\n\nDo you want to continue?`, { ...S1, icon: "warning", def: st.login ? 1 : 0 })) { working(false); return false; }
      // as Thunderbird's own news account wizard does it (AccountWizard.js): no server name in the log-on data, plain text identity
      const srv = MailServices.accounts.createIncomingServer(null, st.host, "nntp"), acc = MailServices.accounts.createAccount(), id = MailServices.accounts.createIdentity();
      srv.port = port; srv.socketType = sec; id.composeHtml = false; id.fullName = st.name; id.email = st.email; id.valid = true; acc.addIdentity(id);
      srv.valid = false; acc.incomingServer = srv; srv.valid = true; acc.incomingServer = srv;
      if (st.login) { srv.QueryInterface(Ci.nsINntpIncomingServer).pushAuth = true; if (st.pw) await saveNewsLogin(srv, st.user, st.pw); }
      MailServices.accounts.saveAccountInfo();
      try { nameLikeOE(acc); } catch (e) {}
      added(acc);
      a.result = acc.key; busy = false; return true;
    } catch (e) { working(false); OE.log("icw news: " + e + "\n" + e.stack); msg("The account could not be created.\n\n" + (e.message || e), { ...S1, icon: "error" }); return false; }
  }

  // ------------------------------------------------------------------------------------------------ directory service (LDAP)
  if (type == "ldap") {
    W.add("server", "a2230", "Internet Directory Server Name", { next: p => { st.host = p.get(2188).trim().toLowerCase(); st.login = p.get(2195); if (!st.host || !validHost(st.host)) { msg("Please enter a valid LDAP server.", S1); p.focus(2188); return false; } return st.login ? "logon" : "check"; } });
    W.add("logon", "a2231", "Internet Directory Server Logon", { hide: [2253], text: { 2250: "" }, shown: p => { p.enable([2111, 2255], false); p.text(2250, "Outlook Express asks for the password when it first searches this directory.", true); }, next: p => { st.user = p.get(2110).trim(); if (!st.user) { msg("Please enter your account name for logging onto this server.", S1); return false; } return "check"; } });
    W.add("check", "a2232", "Check E-mail Addresses", { shown: (p, back) => { if (!back) p.set(2260, true); }, next: p => { st.check = p.get(2259); return "done"; } });
    W.add("done", "a2240", "Congratulations", { last: true, text: { 2280: "You have successfully entered all of the information required to set up your account.", 2281: "To save these settings, click Finish." }, next: async () => {
      working(true, "Connecting to " + st.host + "...");
      const ssl = await reach(st.host, 636, true); working(false);
      if (!ssl && !ask(`An encrypted connection to ${st.host} could not be made.\n\nDo you want to save the directory service with an unencrypted connection? Your searches${st.login ? " and your password" : ""} can then be read by other people on the network.`, { ...S1, icon: "warning", def: 1 })) return false;
      const pref = MailServices.ab.newAddressBook(st.host, `${ssl ? "ldaps" : "ldap"}://${st.host}:${ssl ? 636 : 389}/??sub?(objectclass=*)`, Ci.nsIAbManager.LDAP_DIRECTORY_TYPE);
      const d = MailServices.ab.getDirectoryFromId(pref); if (st.login) { try { d.QueryInterface(Ci.nsIAbLDAPDirectory).authDn = st.user; } catch (e) {} }
      if (st.check) { prefs.setBoolPref("ldap_2.autoComplete.useDirectory", true); prefs.setCharPref("ldap_2.autoComplete.directoryServer", pref); }
      a.result = pref; return true;
    } });
    await W.show("server");
  }
  W.b.next.classList.add("default"); focusFirst([...W.cur.el.querySelectorAll("input")].find(e => e.offsetParent) || W.b.next);
  a.wizard = W; a.state = st;
}

const added = acc => { for (const f of OE.accountAdded || []) try { f(acc); } catch (e) { OE.log("icw added: " + e); } };
/** the Address Book piece is there and the provider offers contacts through the same sign-in */
function onlineContacts(host) { try { return ChromeUtils.importESModule("chrome://paneless-oe/content/dialogs/book.sys.mjs").hasOnline(host); } catch (e) { return false; } }
export function hasBrowser() {
  try { return Cc["@mozilla.org/uriloader/external-protocol-service;1"].getService(Ci.nsIExternalProtocolService).getProtocolHandlerInfo("https").hasDefaultHandler; } catch (e) { return false; }
}
export function msgWin() {
  const m = Cc["@mozilla.org/messenger/msgwindow;1"].createInstance(Ci.nsIMsgWindow);
  try { m.domWindow = window; } catch (e) {} return m;
}
/** OE names a new account after its server; "server (1)" if the name is taken. */
function nameLikeOE(acc) {
  const s = acc.incomingServer, used = new Set(MailServices.accounts.accounts.filter(x => x.key != acc.key).map(x => x.incomingServer?.prettyName)); let n = s.hostname, i = 0;
  while (used.has(n)) n = `${s.hostname} (${++i})`;
  s.prettyName = n; MailServices.accounts.saveAccountInfo();
}
/** can a (TLS) connection be opened? Certificate errors count as "no": nothing is weakened or remembered here. */
export function reach(host, port, tls, ms = 6000) {
  return new Promise(res => {
    let t, tm, ok = false; const end = v => { if (ok) return; ok = true; clearTimeout(tm); try { t.close(Cr.NS_OK); } catch (e) {} res(v); };
    try {
      t = Cc["@mozilla.org/network/socket-transport-service;1"].getService(Ci.nsISocketTransportService).createTransport(tls ? ["ssl"] : [], host, port, null, null);
      tm = setTimeout(() => end(false), ms);
      const inp = t.openInputStream(0, 0, 0).QueryInterface(Ci.nsIAsyncInputStream), o = t.openOutputStream(0, 0, 0); if (tls) { try { o.write("", 0); } catch (e) {} }
      inp.asyncWait({ onInputStreamReady(i) { try { end(i.available() > 0); } catch (e) { end(false); } } }, 0, 0, Services.tm.mainThread);
      if (tls && port == 636) t.setEventSink({ onTransportStatus(tr, s) { if (s == 0x804b000c) end(true); } }, Services.tm.mainThread);
    } catch (e) { end(false); }
  });
}
/** Thunderbird's password store, under the address its NNTP client looks up (folder.urlForSignon) */
async function saveNewsLogin(server, user, pw) {
  if (!prefs.getBoolPref("signon.rememberSignons", true)) return;
  const l = Cc["@mozilla.org/login-manager/loginInfo;1"].createInstance(Ci.nsILoginInfo), u = server.rootFolder.QueryInterface(Ci.nsIMsgNewsFolder).urlForSignon;
  l.init(u, null, u, user, pw, "", ""); await Services.logins.addLoginAsync(l);
}
