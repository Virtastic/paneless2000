/* PANELESS Outlook Express: Send and Receive, its progress window, the Outbox, the new-mail envelope and the splash screen.
 * Thunderbird does the transfers; this file starts them, shows them as Outlook Express did and collects their errors. */
import { ctx, folder } from "chrome://paneless-oe/content/oe-ctx.sys.mjs";
import { UI } from "chrome://paneless-oe/content/oe-ui.sys.mjs";

const MAIN = "chrome://messenger/content/messenger.xhtml";

export function init(OE) {
  const { S } = OE, pref = Services.prefs, F = Ci.nsMsgFolderFlags, QI = ChromeUtils.generateQI;
  const accounts = () => S.MailServices.accounts, session = () => S.MailServices.mailSession;
  const sendLater = () => Cc["@mozilla.org/messengercompose/sendlater;1"].getService(Ci.nsIMsgSendLater);
  const main = () => Services.wm.getMostRecentWindow("mail:3pane");
  const held = new Set();                                         // a timer nobody holds can be cleared away before it rings
  const timer = (ms, fn) => { const t = Cc["@mozilla.org/timer;1"].createInstance(Ci.nsITimer); held.add(t); t.initWithCallback(() => { held.delete(t); fn(); }, ms, Ci.nsITimer.TYPE_ONE_SHOT); return t; };
  const servers = () => accounts().allServers.filter(s => s.type != "none" && s.type != "im" && s.protocolInfo?.canGetMessages);
  const outbox = () => { try { return sendLater().getUnsentMessagesFolder(null) || accounts().localFoldersServer.rootFolder.getFolderWithFlags(F.Queue); } catch (e) { return null; } };
  const unsent = () => outbox()?.getTotalMessages(false) || 0;
  const smtpName = id => { try { const k = id?.smtpServerKey, o = S.MailServices.outgoingServer; const s = (k && o.servers.find(x => x.key == k)) || o.defaultServer; return s?.description || s?.serverURI?.host || "mail"; } catch (e) { return "mail"; } };

  // ---- one run of Send and Receive; win/progress.js draws it
  const SR = { tasks: [], errors: [], running: false, hidden: false, win: null, pct: 0, line1: "", line2: "", kind: "recv" };
  SR.wrappedJSObject = SR;
  OE.sendReceive = SR;
  const pane = text => { for (const w of Services.wm.getEnumerator("mail:3pane")) { const e = w.document.getElementById("oe-newmail"); if (e) { e.firstChild.textContent = text; e.toggleAttribute("shown", !!text); } } };
  const draw = () => { try { SR.update?.(); } catch (e) { OE.err("progress", e); } };
  const show = win => {
    if (SR.hidden || OE.plain) return;
    if (SR.win && !SR.win.closed) { SR.win.focus(); return; }
    SR.win = (win && !win.closed ? win : main())?.openDialog(OE.BASE + "win/progress.xhtml", "_blank", "chrome,titlebar,dialog=yes,dependent=yes,centerscreen,resizable=no,minimizable=no", SR);
  };
  const begin = () => { if (SR.running) return; Object.assign(SR, { running: true, hidden: false, tasks: [], errors: [], pct: 0, line1: "", line2: "", details: false, got: 0, rejected: false }); };
  const error = text => { const t = String(text).trim(); if (t && !SR.errors.includes(t)) SR.errors.push(t); };
  const finish = () => {
    if (!SR.running || SR.tasks.some(t => t.state == "run" || t.state == "wait")) { draw(); return; }
    SR.running = false; SR.line2 = ""; SR.pct = SR.errors.length ? 0 : 100;
    SR.line1 = SR.errors.length ? "One or more errors occurred." : "The requested tasks were completed successfully.";
    if (SR.tasks.some(t => t.recv)) pane(SR.got ? `${SR.got} new message(s)` : "No new messages"); else pane("");
    draw();
    if (SR.errors.length && !SR.quiet) { if (!SR.win) { SR.hidden = false; show(); } if (SR.showErrors) SR.showErrors(); else SR.details = true; if (SR.win) timer(300, () => { SR.showErrors?.(); draw(); }); }
    else timer(400, () => { if (!SR.running && SR.win && !SR.errors.length) SR.win.close(); });
    main()?.OEupdate?.();
    timer(200, () => SR.idle?.());
  };
  SR.stop = () => {
    for (const t of SR.tasks) if (t.state == "run" || t.state == "wait") { try { t.cancel?.(); } catch (e) {} t.state = "stop"; }
    finish();
  };

  // ---- receiving. Thunderbird's own progress texts and bar (the main window's status feedback) are shown in our window too
  const status = s => {
    if (!SR.running || !SR.tasks.some(t => t.recv && t.state == "run")) return;
    const m = /(\d+)\D+(\d+)/.exec(s || "");
    SR.line2 = /download|receiv/i.test(s) && m ? `Receiving message ${m[1]} of ${m[2]}...` : /connect/i.test(s) ? `Connecting to '${SR.name}'...` : /login|log in|authent/i.test(s) ? "Authorizing..." : /check|look/i.test(s) ? "Receiving list of messages from server..." : SR.line2;
    draw();
  };
  OE.onLoad(MAIN, win => {
    const fb = win.MsgStatusFeedback;
    if (!fb) return;
    const { showStatusString, showProgress } = fb;
    fb.showStatusString = function (s) { status(s); return showStatusString.call(this, s); };
    fb.showProgress = function (p) { if (SR.running && SR.tasks.some(t => t.recv && t.state == "run")) { SR.pct = p; draw(); } return showProgress.call(this, p); };
  });
  const receive = (win, s) => {
    const name = s.prettyName, inbox = s.rootFolder.getFolderWithFlags(F.Inbox) || s.rootFolder;
    const t = { text: `Check for new messages on '${name}'.`, state: "run", recv: true, server: s };
    SR.tasks.push(t); SR.kind = "recv"; SR.name = name; SR.line1 = `Checking for new messages on '${name}'...`; SR.line2 = `Connecting to '${name}'...`; SR.pct = -1;
    const before = inbox.getNumUnread(true), w = main() || win, mw = w.msgWindow || session().topmostMsgWindow;
    let idle = null;
    const done = code => {
      if (t.state != "run") return;
      idle?.cancel();
      t.state = Components.isSuccessCode(code) && !t.failed ? "ok" : "bad";
      if (t.state == "bad" && !t.failed) error(`${SR.rejected ? "There was a problem logging onto your mail server. Your Password was rejected." : reason(code, s)}\nAccount: '${name}', Server: '${(s.hostName ?? s.hostname)}', Protocol: ${s.type.toUpperCase()}, Port: ${s.port}, Secure(SSL): ${s.socketType == 3 ? "Yes" : "No"}, Error Number: 0x${(code >>> 0).toString(16).toUpperCase()}`);
      timer(150, () => { SR.got += Math.max(0, inbox.getNumUnread(true) - before); finish(); });
    };
    t.cancel = () => { try { s.closeCachedConnections(); } catch (e) {} };
    t.alive = () => { idle?.cancel(); idle = timer(90000, () => done(Cr.NS_ERROR_NET_TIMEOUT)); };
    t.alive();
    const listener = { QueryInterface: QI(["nsIUrlListener"]), OnStartRunningUrl() {}, OnStopRunningUrl(url, code) {
      if (!Components.isSuccessCode(code)) { try { certificate(url, code, t); } catch (e) {} }
      done(code);
    } };
    inbox.biffState = Ci.nsIMsgFolder.nsMsgBiffState_NoMail; inbox.clearNewMessages();
    try { s.getNewMessages(inbox, mw, listener); } catch (e) { done(e.result || Cr.NS_ERROR_FAILURE); }
  };
  const reason = (code, s) => ({
    [Cr.NS_ERROR_UNKNOWN_HOST]: `The host '${(s.hostName ?? s.hostname)}' could not be found. Please verify that you have entered the server name correctly.`,
    [Cr.NS_ERROR_CONNECTION_REFUSED]: "The connection to the server has failed.",
    [Cr.NS_ERROR_NET_TIMEOUT]: "Your server has not responded for some time. Possible causes include server problems, network problems, or a long period of inactivity.",
    [Cr.NS_ERROR_NET_RESET]: "Your server has unexpectedly terminated the connection. Possible causes for this include server problems, network problems, or a long period of inactivity.",
    [Cr.NS_ERROR_NET_INTERRUPT]: "Your server has unexpectedly terminated the connection. Possible causes for this include server problems, network problems, or a long period of inactivity.",
    [Cr.NS_ERROR_OFFLINE]: "You are currently working offline.",
  })[code] || "The connection to the server has failed.";
  // a certificate that cannot be verified stops the connection, as Thunderbird decides; the note says why
  const certificate = (url, code, t) => {
    const nss = Cc["@mozilla.org/nss_errors_service;1"].getService(Ci.nsINSSErrorsService);
    if (nss.getErrorClass(code) != Ci.nsINSSErrorsService.ERROR_CLASS_BAD_CERT) return;
    t.failed = true;
    error(`The server you are connected to is using a security certificate that could not be verified.\n${nss.getErrorMessage(code)}\nServer: '${url.host}'. The connection was closed.`);
    session().alertCertError(url.QueryInterface(Ci.nsIMsgMailNewsUrl).failedSecInfo, url);
  };
  // what Thunderbird would show in a box of its own while we run goes to the Errors tab
  const alerts = { QueryInterface: QI(["nsIMsgUserFeedbackListener"]), onCertError() {},
    onAlert(text, url) {
      if (!SR.running || OE.plain) return false;
      let s = null; try { s = url?.server; } catch (e) {}
      const t = SR.tasks.find(x => x.recv && x.state == "run" && (!s || x.server.key == s.key));
      if (!t) return false;
      t.failed = true;
      error(`${text}\nAccount: '${t.server.prettyName}', Server: '${(t.server.hostName ?? t.server.hostname)}', Protocol: ${t.server.type.toUpperCase()}, Port: ${t.server.port}, Secure(SSL): ${t.server.socketType == 3 ? "Yes" : "No"}`);
      return true;
    } };

  // ---- sending: every transfer from the Outbox comes through here, whoever started it
  let sendTask = null, sendWin = null;
  const sending = {
    QueryInterface: QI(["nsIMsgSendLaterListener"]),
    onStartSending(total) {
      if (OE.plain || !total) return;
      begin();
      sendTask = { text: "", state: "run", total, cancel: () => {} };
      SR.tasks.push(sendTask); SR.kind = "send"; this.text(null, 0); show(sendWin); draw();
    },
    text(id, n) { const name = smtpName(id || accounts().defaultAccount?.defaultIdentity); sendTask.text = `Send ${sendTask.total} message(s) using '${name}'.`; SR.line1 = `Sending mail using '${name}'...`; SR.line2 = n ? `Sending message ${n} of ${sendTask.total}...` : `Connecting to '${name}'...`; },
    onMessageStartSending(n, total, hdr, id) { if (!sendTask) return; this.text(id, n); SR.pct = total ? Math.round(100 * (n - 1) / total) : 0; draw(); },
    onMessageSendProgress(n, total, sent, copied) { if (!sendTask) return; SR.pct = Math.round((100 * (n - 1) + (sent + copied) / 2) / Math.max(1, total)); draw(); },
    onMessageSendError(n, hdr, code, text) { if (!sendTask) return; sendTask.bad = true; const s = hdr?.mime2DecodedSubject; if (text && !SR.errors.some(x => x.includes(text))) error((s ? `Subject '${s}': ` : "") + text); draw(); },
    onStopSending(code, text, total, ok) {
      if (!sendTask) return;
      if (sendTask.state == "run") sendTask.state = Components.isSuccessCode(code) && !sendTask.bad && ok >= total ? "ok" : "bad";
      if (sendTask.state == "bad" && !SR.errors.length) error(text || "The message could not be sent.");
      if (sendTask.state == "bad") SR.errors = SR.errors.map(x => (/Outbox/.test(x) ? x : x + "\nThe message stays in your 'Outbox' folder."));
      sendTask = null; sendWin = null;
      // new mail is fetched after sending, as Outlook Express does
      const next = SR.then; SR.then = null; if (next) next();
      finish();
    },
  };
  const hook = () => {
    sendLater().addListener(sending); session().addUserFeedbackListener(alerts);
    const rep = ChromeUtils.importESModule("resource:///modules/MessageSend.sys.mjs").MessageSendReport?.prototype;
    if (rep) {                                                   // a failed transfer from the Outbox: the Errors tab instead of a second box
      const old = rep.displayReport;
      rep.displayReport = function (win) {
        if (OE.plain || this.deliveryMode != Ci.nsIMsgCompDeliverMode.SendUnsent || !(sendTask || (SR.win && !SR.win.closed && SR.errors.length))) {
          OE.log("send report in a box, mode " + this.deliveryMode);
          return old.call(this, win);
        }
        const why = this.errMessage || "The message could not be sent.";
        if (sendTask) { sendTask.bad = true; error(why); } else SR.errors = SR.errors.map(x => x.replace("The message could not be sent.", () => why));     // the end was reported first
        draw(); return undefined;
      };
      OE.onPlain(() => { rep.displayReport = old; });
    }
    OE.onPlain(() => { try { sendLater().removeListener(sending); session().removeUserFeedbackListener(alerts); } catch (e) {} });
  };

  // The mail server closes the connection in the middle of a message without an error: Thunderbird (153) then waits for ever, and nothing more can be
  // sent. Here the transfer ends as interrupted and the message stays in the Outbox. An answer that came just before the end still counts.
  const C = ChromeUtils.importESModule("resource:///modules/SmtpClient.sys.mjs").SmtpClient?.prototype;
  if (typeof C?.connect == "function") {
    const connect = C.connect;
    // from the greeting to the last answer, but never while the password is being checked or asked for: Thunderbird connects again there by itself
    const mid = c => c._dataMode || [C._actionGreeting, C._actionEHLO, C._actionHELO, C._actionSTARTTLS, C._actionMAIL, C._actionRCPT, C._actionDATA, C._actionStream].includes(c._currentAction);
    C.connect = function () {
      // a message already reported as not sent waits in the Outbox: a late "Retry" in the password question must not send it behind the Outbox's back
      if (this.onerror.oeTold && !OE.plain) { this._free(); return undefined; }
      if (!("oeTold" in this.onerror)) { const e = this.onerror, f = this.onerror = (...a) => { f.oeTold = true; return e(...a); }; f.oeTold = false; }
      if (!this.oeClose && typeof this._onClose == "function") {
        const old = this.oeClose = this._onClose;
        this._onClose = (ev = true) => {
          const busy = ev !== false && !this._freed && !this._authenticating && mid(this) && !(ev?.target && ev.target != this.socket), report = this.onerror, sock = this.socket;
          old(ev);
          if (busy && !OE.plain) timer(1500, () => { if (this.onerror != report || this.socket == sock) report(Cr.NS_ERROR_NET_INTERRUPT, "", null); });      // reported once only; not while it tries again
        };
      }
      const r = connect.call(this);
      // a connection that broke while the text was under way is not always reported either: ask the system every two seconds, only during a message
      const sock = this.socket; let dead = 0;
      const look = () => {
        if (this._freed || this.socket != sock || OE.plain) return;
        try { dead = mid(this) && !this._authenticating && !sock.transport.isAlive() ? dead + 1 : 0; } catch (e) { dead = 0; OE.log("mail connection: " + e); }
        if (dead > 1) { this.close(true); if (!this._freed) this._onClose({ target: sock }); } else timer(2000, look);
      };
      timer(2000, look);
      return r;
    };
    OE.onPlain(() => { C.connect = connect; });
  }

  // ---- commands
  const online = win => {
    if (!Services.io.offline) return true;
    if (OE.messageBox(win, { text: "You are currently working offline.  Would you like to go online now?", icon: "question", buttons: ["&Yes", "&No"] }) != 0) return false;
    Services.io.offline = false; return true;
  };
  const start = (win, { recv, send }) => {
    if (SR.running) { SR.hidden = false; show(win); return; }
    if (!servers().length && !(send && unsent())) { OE.needAccount(win) || void 0; return; }
    if (!online(win)) return;
    begin(); show(win);
    const get = () => { for (const s of recv || []) receive(win, s); draw(); };
    if (recv?.length) pane("Checking mail...");
    if (send && unsent()) {
      SR.then = get; sendWin = win;
      try { sendLater().sendUnsentMessages(accounts().defaultAccount?.defaultIdentity || accounts().allIdentities[0] || null); }
      catch (e) { SR.then = null; error("The message could not be sent."); OE.err("send", e); get(); }
      timer(8000, () => { if (SR.then && !sendTask) { SR.then = null; get(); if (!SR.tasks.length) finish(); } });   // nothing was sent after all
    } else get();
    if (!SR.tasks.length && !SR.then) finish();
  };
  const reg = (id, o) => OE.registerCommand(id, win => start(win, o()), () => accounts().accounts.some(a => a.incomingServer && a.incomingServer.type != "none"));
  reg("sendrecv.all", () => ({ recv: servers(), send: true })); reg("sendrecv.receive", () => ({ recv: servers() })); reg("sendrecv.send", () => ({ send: true }));
  OE.accountItems = () => { const l = servers(); return l.length ? [0, ...l.map(s => ({ l: s.prettyName.replace(/&/g, "&&") + (accounts().defaultAccount?.incomingServer == s ? " (Default)" : ""), p: `Checks for new messages on '${s.prettyName}'.`, fn: w => start(w, { recv: [s], send: true }) }))] : []; };
  OE.registerCommand("offline.sendnow", win => start(win, { send: true }));

  /** Send what waits in the Outbox now, without asking. A message queued during a transfer goes out right after it. */
  let again = false;
  OE.flushOutbox = () => timer(50, () => {
    if (OE.plain || Services.io.offline || !unsent() || !accounts().allIdentities.length) return;
    if (SR.running) { again = true; return; }
    again = false; begin(); sendWin = main();
    try { sendLater().sendUnsentMessages(accounts().defaultAccount?.defaultIdentity || accounts().allIdentities[0]); }
    catch (e) { SR.running = false; OE.err("send", e); return; }
    timer(8000, () => { if (SR.running && !SR.tasks.length) SR.running = false; });
  });
  SR.idle = () => { if (again) { again = false; if (!SR.errors.length) OE.flushOutbox(); } };
  // "Send and receive messages at startup": Thunderbird fetches, the Outbox is ours
  OE.onLoad(MAIN, () => { if (!SR.started) { SR.started = true; timer(6000, () => { if (accounts().allServers.some(s => s.type != "none" && s.loginAtStartUp)) OE.flushOutbox(); }); } });

  // ---- an unsent message opens in its window again; it leaves the Outbox when it is sent or saved
  OE.editUnsent = win => { for (const h of (ctx(win).a3?.gDBView?.getSelectedMsgHdrs() || []).slice(0, 10)) S.MailServices.compose.OpenComposeWindow(null, h, h.folder.getUriForMsg(h), Ci.nsIMsgCompType.Draft, Ci.nsIMsgCompFormat.Default, accounts().allIdentities.find(i => i.key == h.getStringProperty("identityKey")) || null, null, null); };

  // The Outbox is handled here; Thunderbird need not ask about it at the start as well
  pref.getDefaultBranch("").setIntPref("offline.send.unsent_messages", 2);
  OE.onPlain(() => pref.getDefaultBranch("").setIntPref("offline.send.unsent_messages", 0));

  // ---- questions about unsent messages on the way out and when going online
  const askUnsent = win => {                                      // true: stay, the messages are being sent
    if (OE.plain || !win || Services.io.offline || SR.running || !unsent() || !accounts().allIdentities.length) return false;
    if (OE.messageBox(win, { text: "You have unsent messages in your Outbox.\nDo you want to send them now?", icon: "question", buttons: ["&Yes", "&No"] }) != 0) { SR.asked = true; return false; }
    start(win, { send: true });
    return true;
  };
  Services.obs.addObserver(cancel => {
    if (cancel.QueryInterface(Ci.nsISupportsPRBool).data || SR.asked) return;
    if (askUnsent(main())) cancel.data = true;
  }, "quit-application-requested");
  // closing the last window ends the program without that notification
  OE.onLoad(MAIN, win => win.addEventListener("close", e => {
    if (e.target != win && e.target != win.document) return;
    if ([...Services.wm.getEnumerator(null)].some(w => w != win && !w.closed && w != SR.win) || SR.asked) return;
    if (askUnsent(win)) { e.preventDefault(); e.stopImmediatePropagation(); }
  }, true));

  // ---- new mail: sound (Thunderbird, sound scheme) and an envelope in the notification area until the program is looked at
  let tray = null;
  const HELPER = "/usr/lib/paneless/oe-tray";
  const gone = () => { const p = tray; tray = null; if (p) { try { p.kill(); } catch (e) {} } };
  const envelope = async () => {
    if (tray || OE.plain || pref.getBoolPref("paneless.oe.notray", false)) return;
    const { Subprocess } = ChromeUtils.importESModule("resource://gre/modules/Subprocess.sys.mjs");
    if (!(await IOUtils.exists(HELPER))) return;
    tray = true;
    try {
      const p = await Subprocess.call({ command: HELPER, arguments: [], stderr: "ignore" });
      if (tray !== true) { p.kill(); return; }
      tray = p;
      const line = await p.stdout.readString();                  // "open" = double-click
      if (tray == p) tray = null;
      if (line.includes("open")) { const w = main(); if (w) { w.restore?.(); w.focus(); OE.run("go.inbox", w); } }
    } catch (e) { tray = null; OE.err("tray", e); }
  };
  OE.newMail = envelope;
  const biff = { QueryInterface: QI(["nsIFolderListener"]), onFolderIntPropertyChanged(f, prop, o, n) {
    // a check for mail changes the state of the server; a message announced over an open connection (IMAP IDLE, as with Gmail) comes as the second one
    if (prop == "BiffState" ? n == Ci.nsIMsgFolder.nsMsgBiffState_NewMail : prop == "NewMailReceived" && n > 0) envelope();
  } };
  OE.onLoad(MAIN, win => {
    win.addEventListener("focus", gone, true);
    for (const e of ["mousedown", "keydown"]) win.addEventListener(e, gone, true);
  });

  const go = () => { try { hook(); session().AddFolderListener(biff, Ci.nsIFolderListener.intPropertyChanged); } catch (e) { OE.err("send and receive", e); } };
  if (Services.startup.startingUp === false) go(); else Services.obs.addObserver(function f() { Services.obs.removeObserver(f, "mail-startup-done"); go(); }, "mail-startup-done");
  Services.obs.addObserver(gone, "quit-application-granted");

  // ---- the splash screen, while the first window is on its way
  try { splash(); } catch (e) { OE.err("splash", e); }
  function splash() {
    if (pref.getBoolPref("paneless.oe.nosplash", false) || Services.appinfo.inSafeMode || Services.env.exists("PANELESS_OE_NOSPLASH")) return;   // the Address Book on its own
    const f = () => {
      Services.obs.removeObserver(f, "final-ui-startup");
      if (OE.plain) return;
      let w = null;
      try { w = Services.ww.openWindow(null, OE.BASE + "win/splash.xhtml", "_blank", "chrome,titlebar=no,dialog=yes,resizable=no,minimizable=no,close=no,centerscreen,alwaysontop,width=400,height=247", null); } catch (e) { OE.err("splash", e); return; }
      let closed = false;
      const end = () => { if (!closed) { closed = true; try { w.close(); } catch (e) {} } };
      OE.onLoad(MAIN, () => timer(700, end));
      timer(8000, end);
    };
    Services.obs.addObserver(f, "final-ui-startup");
  }
}
