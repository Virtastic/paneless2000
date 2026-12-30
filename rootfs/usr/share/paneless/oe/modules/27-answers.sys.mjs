/* PANELESS Outlook Express: answers to meeting requests go the way of every other message: saved in the Outbox first, sent from there. An answer
 * that cannot be sent waits in the Outbox for Send/Recv. Which invitation has which answer is kept in the settings of the profile (message numbers
 * only), so the line in the message is right after a restart as well. Thunderbird writes the answer and decides whether one may be sent. */
import { ctx } from "chrome://paneless-oe/content/oe-ctx.sys.mjs";
import { cal } from "resource:///modules/calendar/calUtils.sys.mjs";
import { CalItipEmailTransport } from "resource:///modules/CalItipEmailTransport.sys.mjs";
import { MessageSend } from "resource:///modules/MessageSend.sys.mjs";

const PREF = "paneless.oe.answers", MAX = 300, bare = id => String(id || "").replace(/^\s*<|>\s*$/g, "");

export function init(OE) {
  const { S } = OE, pref = Services.prefs, accounts = () => S.MailServices.accounts;
  // invitation -> { uid, st: ACCEPTED|TENTATIVE|DECLINED, id: message number of the answer, state: start|queued|sent }
  let book = {};
  try { book = JSON.parse(pref.getStringPref(PREF, "{}")) || {}; } catch (e) { OE.err("answers", e); }
  const jobs = new Map(), stopped = new Set();                  // invitation -> the click being worked on; answers given up: never to be sent late
  const save = () => {
    const k = Object.keys(book); for (const x of k.slice(0, Math.max(0, k.length - MAX))) delete book[x];
    pref.setStringPref(PREF, JSON.stringify(book)); try { pref.savePrefFile(null); } catch (e) { OE.err("answers", e); }
    changed();
  };
  const changed = () => { for (const w of Services.wm.getEnumerator(null)) { try { ctx(w).am?.oeNotices?.(); } catch (e) {} } };
  const outbox = () => Cc["@mozilla.org/messengercompose/sendlater;1"].getService(Ci.nsIMsgSendLater).getUnsentMessagesFolder(null);
  /** Is the message in the Outbox? null: cannot be told now (then nobody is invited to answer a second time). */
  const waiting = id => { try { const f = outbox(); return f?.filePath.exists() ? !!f.msgDatabase.getMsgHdrForMessageID(id) : false; } catch (e) { return null; } };
  const sending = () => { const r = OE.sendReceive; return !!r?.running && r.tasks.some(t => !t.recv && t.state == "run"); };

  // ---- what became of the answer: "" (none yet), busy, sending, waiting, sent, lost (not sent: it can be answered again)
  const status = key => {
    const r = book[key]; if (jobs.has(key)) return "busy"; if (!r) return "";
    if (r.state == "sent") return "sent";
    if (!r.id) return "lost";
    const there = waiting(r.id);
    return there === false || (r.state == "failed" && !there) ? "lost" : r.flush || sending() ? "sending" : "waiting";
  };

  // ---- Thunderbird's sender of invitations and answers: the Outbox instead of the open line
  const T = CalItipEmailTransport.prototype, { sendItems, getMsgSend } = T;
  let now = null;
  T.sendItems = function (to, itip, from) {
    if (OE.plain) return sendItems.call(this, to, itip, from);
    const uid = itip.getItemList()[0]?.id, reply = itip.responseMethod == "REPLY";
    if (reply && stopped.has(uid)) return false;
    const job = reply ? [...jobs.values()].find(j => j.uid == uid) : null;
    // an answer changed in the window of the event belongs to the same invitation
    const key = job?.key || (reply && Object.keys(book).findLast(k => book[k].uid == uid)) || null;
    now = { job, key, uid, st: from?.participationStatus };
    let ok = false;
    try { ok = sendItems.call(this, to, itip, from); } catch (e) { OE.err("answer", e); } finally { now = null; }
    if (!ok) job?.end(false);
    return ok;
  };
  T.getMsgSend = function () {
    const real = getMsgSend.call(this), me = now;
    if (OE.plain || !me) return real;
    return { sendMessageFile: (identity, account, fields, file, del, digest, mode, replace, listener, password) => {
      const id = bare(fields.messageId);
      if (me.key) { book[me.key] = { uid: me.uid, st: me.st, id, state: "start" }; save(); }
      let over = false;
      const done = (tries = 0) => {                              // believed only when the message is in the Outbox
        if (over) return;
        const there = waiting(id);
        if (!there && tries < 30) { later(100, () => done(tries + 1)); return; }
        over = true;
        if (there === false) { OE.log("answer not saved in the Outbox"); if (me.key) { book[me.key].state = "failed"; save(); } me.job?.end(false); return; }
        const flush = pref.getBoolPref("paneless.oe.sendNow", true) && !Services.io.offline;
        if (me.key) { Object.assign(book[me.key], { state: "queued" }); if (flush) Object.defineProperty(book[me.key], "flush", { value: true, configurable: true }); save(); }
        me.job?.end(true);
        if (flush) { OE.flushOutbox?.(); later(3000, settle); }
      };
      const heard = { QueryInterface: ChromeUtils.generateQI(["nsIMsgSendListener", "nsIMsgCopyServiceListener"]),
        onStartSending() {}, onProgress() {}, onSendProgress() {}, onStatus() {}, onStopSending() {}, onGetDraftFolderURI() {}, onSendNotPerformed() {}, onTransportSecurityError() {},
        onStartCopy() {}, setMessageKey() {}, getMessageId() { return ""; }, onStopCopy() { done(); } };
      try { Promise.resolve(real.sendMessageFile(identity, account, fields, file, del, digest, Ci.nsIMsgSend.nsMsgQueueForLater, replace, heard, "")).catch(e => { OE.err("answer", e); done(); }); }
      catch (e) { OE.err("answer", e); done(); }
      later(60000, () => done(30));
    } };
  };
  const timers = new Set();
  const later = (ms, fn) => { const t = Cc["@mozilla.org/timer;1"].createInstance(Ci.nsITimer); timers.add(t); t.initWithCallback(() => { timers.delete(t); fn(); }, ms, Ci.nsITimer.TYPE_ONE_SHOT); };
  const settle = () => { if (sending()) { later(1000, settle); return; } for (const r of Object.values(book)) if (r.flush) delete r.flush; changed(); };

  // ---- the server has taken an answer: noted at once, before the copy to Sent Items. If that copy fails, the message stays in the Outbox;
  // the next Send/Recv then finishes the copy and does not send the answer a second time.
  const M = MessageSend.prototype, { notifyListenerOnStopSending, _deliverAsMail } = M;
  const mine = m => { const id = m._deliverMode == Ci.nsIMsgSend.nsMsgSendUnsent && bare(m._compFields?.messageId); return id ? Object.values(book).find(r => r.id == id) : null; };
  M.notifyListenerOnStopSending = function (msgId, code, ...rest) {
    try { const r = !OE.plain && Components.isSuccessCode(code) && mine(this); if (r) { r.state = "sent"; delete r.flush; save(); } } catch (e) { OE.err("answer sent", e); }
    return notifyListenerOnStopSending.call(this, msgId, code, ...rest);
  };
  M._deliverAsMail = function () {
    if (!OE.plain && mine(this)?.state == "sent") return this.sendDeliveryCallback(null, Cr.NS_OK, null, null);
    return _deliverAsMail.call(this);
  };
  const listen = { QueryInterface: ChromeUtils.generateQI(["nsIMsgSendLaterListener"]), onStartSending() { changed(); }, onMessageStartSending() {}, onMessageSendProgress() {}, onMessageSendError() {}, onStopSending() { later(300, settle); } };
  const service = Cc["@mozilla.org/messengercompose/sendlater;1"].getService(Ci.nsIMsgSendLater);
  const go = () => service.addListener(listen);
  if (Services.startup.startingUp === false) go(); else Services.obs.addObserver(function f() { Services.obs.removeObserver(f, "mail-startup-done"); go(); }, "mail-startup-done");
  // the line follows a message that is taken out of the Outbox by hand
  S.MailServices.mailSession.AddFolderListener({ QueryInterface: ChromeUtils.generateQI(["nsIFolderListener"]), onMessageRemoved(f) { if (f.getFlag(Ci.nsMsgFolderFlags.Queue)) later(300, changed); } }, Ci.nsIFolderListener.removed);
  OE.onPlain(() => { Object.assign(T, { sendItems, getMsgSend }); Object.assign(M, { notifyListenerOnStopSending, _deliverAsMail }); try { service.removeListener(listen); } catch (e) {} });

  // ---- the click
  const wait = async (ok, ms) => { for (let n = 0; n < ms / 100; n++) { if (await ok()) return true; await new Promise(r => later(100, r)); } return false; };
  const find = async (c, item) => {
    let it = await c?.getItem(item.id); if (it && item.recurrenceId && it.recurrenceInfo) it = it.recurrenceInfo.getOccurrenceFor(item.recurrenceId);
    return it || null;
  };
  /** No answer has gone out: the event in the calendar is "not answered yet" again, and Thunderbird offers the three answers once more. */
  const reopen = async am => {
    const I = am.calImipBar, x = I.loadingItipItem, it = x && await find(x.targetCalendar, x.getItemList()[0]);
    const who = it && cal.itip.getInvitedAttendee(it);
    if (who && who.participationStatus != "NEEDS-ACTION") {
      const n = it.clone(), a = who.clone(); n.removeAttendee(who); a.participationStatus = "NEEDS-ACTION"; n.addAttendee(a);
      await n.calendar.modifyItem(n, it);
    }
    if (!x) return false;
    I.showImipBar(x, x.receivedMethod);
    return wait(() => I.itipItem == x && !!I.actionFunc && (!who || /NEEDS-ACTION/.test(I.actionFunc.method)), 5000);
  };
  OE.answers = {
    key: am => am.gMessage?.messageId || am.gMessageURI,
    status, answer: key => book[key]?.st,
    /** One click on Accept, Tentative or Decline. "sent": on its way over the Outbox; "server": the calendar's own server answers; "": nothing done; "failed": not sent. */
    async click(am, st) {
      const key = this.key(am), uri = am.gMessageURI, was = status(key);
      if (was && was != "lost") return "";
      const I = am.calImipBar;
      if (was == "lost" && !(await reopen(am))) return "failed";
      if (am.gMessageURI != uri || jobs.has(key)) return "";
      const item = I.itipItem.getItemList()[0], uid = item.id;
      let end; const result = new Promise(r => (end = r));
      const before = book[key]; let r = "failed";
      jobs.set(key, { key, uid, end }); stopped.delete(uid); book[key] = { uid, st, state: "start" }; save();     // a power cut from here on: "has not been sent"
      try {
        if (!I.executeAction(st, "AUTO")) { if (before) book[key] = before; else delete book[key]; r = ""; return r; }     // a question was answered with Cancel
        const c = I.itipItem.targetCalendar;
        const quiet = (async () => {                               // the event is saved, but no answer was written: does the server of the calendar do it?
          const saved = await wait(async () => { const it = await find(c, item); return !!it && cal.itip.getInvitedAttendee(it)?.participationStatus == st; }, 20000);
          await new Promise(x => later(3000, x));
          return book[key]?.id ? new Promise(() => {}) : saved && c.supportsScheduling ? "server" : false;
        })().catch(e => { OE.err("answer", e); return false; });
        const x = await Promise.race([result, quiet]);
        r = x === true ? "sent" : x || "failed";
        if (r == "server") delete book[key];
        if (x === false && !book[key].id) stopped.add(uid);        // given up: nothing goes out for this click any more
        if (r == "failed") { book[key].state = "failed"; if (am.gMessageURI == uri) await reopen(am); }
      } finally { jobs.delete(key); save(); }
      return r;
    },
  };
}
