// Signatures as Outlook Express keeps them: a named list, one default, some tied to accounts. Thunderbird has one signature per identity,
// so the list lives in paneless.oe.signatures and is written to the identities; Insert > Signature reads the same list.
const { MailServices } = ChromeUtils.importESModule("resource:///modules/MailServices.sys.mjs");
const P = Services.prefs, KEY = "paneless.oe.signatures";
/** {all, noReply, list: [{name, file: bool, text, path, def, accounts: [account key]}]} */
export function loadSigs() {
  try { const o = JSON.parse(P.getStringPref(KEY)); if (Array.isArray(o.list)) return o; } catch (e) {}
  // first use: take over signatures that already exist, so none is lost
  const o = { all: false, noReply: true, list: [] };
  for (const a of MailServices.accounts.accounts) for (const i of a.identities) {
    const f = i.attachSignature && i.signature; if (!i.htmlSigText && !f) continue;
    o.all = true; const e = { name: "Signature #" + (o.list.length + 1), file: !!f, text: f ? "" : i.htmlSigText, html: !!i.htmlSigFormat, path: f ? i.signature.path : "", accounts: [a.key] };
    const same = o.list.find(x => x.text == e.text && x.path == e.path); if (same) same.accounts.push(a.key); else o.list.push(e); o.noReply = !i.sigOnReply;
  }
  if (o.list[0]) o.list[0].def = true; return o;
}
export function saveSigs(o) { P.setStringPref(KEY, JSON.stringify(o)); pushSigs(o); }
export const sigFor = (o, key) => o.list.find(s => s.accounts?.includes(key)) || o.list.find(s => s.def) || null;
export function pushSigs(o = loadSigs()) {
  if (!P.prefHasUserValue(KEY)) return;
  for (const a of MailServices.accounts.accounts) for (const i of a.identities) {
    const s = o.all ? sigFor(o, a.key) : null; i.suppressSigSep = true; i.sigOnReply = i.sigOnForward = !o.noReply; i.attachSignature = false; i.htmlSigText = "";
    if (s?.file && s.path) { try { const f = Cc["@mozilla.org/file/local;1"].createInstance(Ci.nsIFile); f.initWithPath(s.path); i.signature = f; i.attachSignature = true; } catch (e) {} }
    else if (s) { i.htmlSigText = s.text; i.htmlSigFormat = !!s.html; }
  }
}
