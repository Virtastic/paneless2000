// Tools > Options, the ten pages of Outlook Express 5. Each working control is a real Thunderbird preference or account setting.
// A control without an equivalent is greyed and shows what Thunderbird really does.
import { OE, MailServices, Page, Sheet, ListView, X, Y, el, px, icon, size, title, msg, ask, child, dialog, ui, cap, close, setText, prefs, guard, arg, strip, winPath } from "chrome://paneless-oe/content/dialogs/engine.mjs";
import { loadSigs, saveSigs } from "chrome://paneless-oe/content/dialogs/sigs.mjs";
import { COLORS, HTML_PT, swatches } from "chrome://paneless-oe/content/dialogs/font.mjs";
import { ico } from "chrome://paneless-oe/content/dialogs/accounts.mjs";
const AC = MailServices.accounts, own = () => arg.owner || Services.wm.getMostRecentWindow("mail:3pane");
const B = (k, d = false) => prefs.getBoolPref(k, d), I = (k, d = 0) => prefs.getIntPref(k, d), S = (k, d = "") => prefs.getStringPref(k, d);
const servers = (...t) => AC.accounts.map(a => a.incomingServer).filter(s => s && t.includes(s.type));
const mail = () => servers("imap", "pop3").filter(s => !s.getBoolValue("oe_exclude")), news = () => servers("nntp");
const idents = (...t) => AC.accounts.filter(a => a.incomingServer && t.includes(a.incomingServer.type)).flatMap(a => a.identities);
const mids = () => idents("imap", "pop3", "none"), nids = () => idents("nntp");
const art = o => ({ art: Object.fromEntries(Object.entries(o).map(([k, i]) => [k, strip("opt32", i, 32)])) });
/** simple two-way binding: rows [id, read(), write(v)]. Only what changed is written: opening a page never touches a preference. */
function bind(p, rows) { p.rows = rows; for (const r of rows) { p.set(r[0], r[1]()); r[3] = p.get(r[0]); } }
function save(p) { for (const r of p.rows || []) { const v = p.get(r[0]); if (v !== r[3]) { r[2](v); r[3] = v; } } }
const pref = (id, k, d) => [id, () => B(k, d), v => prefs.setBoolPref(k, v)];
const each = (id, list, k, k2, d) => [id, () => { const l = list(); return l.length ? l.every(i => i[k]) : B(k2, d); }, v => { for (const i of list()) i[k] = v; if (k2) prefs.setBoolPref(k2, v); }];
const num = (p, id, lo, hi, text) => { const v = +p.get(id); if (p.c[id].input.disabled || (v >= lo && v <= hi && p.get(id) !== "")) return true; msg(text || `Please enter a value between ${lo} and ${hi}.`); p.focus(id); return false; };
const spin = (p, id, lo, hi) => { p.c[id].spin.min = lo; p.c[id].spin.max = hi; };

// ---- "This application is the default Mail / News handler": the desktop's own setting (mimeapps.list; for the Start menu and the mail key also
// helpers.rc), always with our own starter paneless-outlook-express.desktop. Thunderbird's own function would write a starter that goes around it.
const OURS = "paneless-outlook-express.desktop", SCHEMES = { Mail: ["mailto"], News: ["news", "nntp", "snews"] };
const gio = () => Cc["@mozilla.org/gio-service;1"].getService(Ci.nsIGIOService), appId = a => { try { return a.QueryInterface(Ci.nsIGIOMimeApp).id; } catch (e) { return ""; } };
const helpers = () => { const e = Services.env.get("XDG_CONFIG_HOME"); return PathUtils.join(e.startsWith("/") ? e : PathUtils.join(Services.dirsvc.get("Home", Ci.nsIFile).path, ".config"), "xfce4", "helpers.rc"); };
const isHandler = what => { try { return SCHEMES[what].every(s => appId(gio().getAppForURIScheme(s)) == OURS); } catch (e) { return false; } };
async function makeHandler(what) {
  try {
    const all = gio().getAppsForURIScheme("mailto"), our = Array.from({ length: all.length }, (_, i) => all.queryElementAt(i, Ci.nsIGIOMimeApp)).find(a => a.id == OURS);
    if (!our) throw new Error(OURS + " is not registered");
    for (const s of SCHEMES[what]) our.setAsDefaultForURIScheme(s);
    if (what == "Mail") {
      const f = helpers(), t = await IOUtils.readUTF8(f).catch(() => "");
      if (/^MailReader=/m.test(t)) await IOUtils.writeUTF8(f, t.replace(/^MailReader=.*$/m, "MailReader=paneless-outlook-express"), { tmpPath: f + ".new" });
    }
  } catch (e) { OE.err("default " + what, e); msg(`Outlook Express could not be made the default ${what} handler.`); }
}

// ---------------------------------------------------------------------------------------------- General
const general = { name: "General", key: "o51", hide: [2033], ...art({ 2171: 17, 2172: 1, 2173: 18 }),
  init(p) {
    const biff = () => { const l = mail(); return l.length ? l.some(s => s.doBiff) : B("mail.server.default.check_new_mail", true); };
    bind(p, [pref(2098, "paneless.oe.startInInbox", false), pref(2124, "paneless.oe.expandUnread", false), pref(1000, "mail.biff.play_sound", true),
      [2144, () => { const l = mail(); return l.length ? l.every(s => s.loginAtStartUp) : B("mail.server.default.login_at_startup"); }, v => { for (const s of mail()) s.loginAtStartUp = v; prefs.setBoolPref("mail.server.default.login_at_startup", v); }],
      [1002, biff, v => { for (const s of mail()) s.doBiff = v; prefs.setBoolPref("mail.server.default.check_new_mail", v); }],
      [1003, () => String(mail()[0]?.biffMinutes || I("mail.server.default.check_time", 10)), v => { for (const s of mail()) s.biffMinutes = +v; prefs.setIntPref("mail.server.default.check_time", +v); }]]);
    p.enable(2037, false); spin(p, 1003, 1, 480); p.c[1105].combo.list = ["Do not connect"]; p.set(1105, "Do not connect"); p.enable(1105, false);
    const up = () => p.enable(1003, p.get(1002)); p.on(1002, up); up(); for (const c of p.anon) if (/connected at this time/.test(c.el.textContent)) c.el.setAttribute("disabled", "true");
    const st = () => { for (const [t, btn, what] of [[2139, 2137, "Mail"], [2140, 2138, "News"]]) { const d = isHandler(what); p.text(t, `This application is ${d ? "the" : "NOT the"} default ${what} handler`); p.enable(btn, !d); } }; st();
    p.on(2137, async () => { await makeHandler("Mail"); st(); }); p.on(2138, async () => { await makeHandler("News"); st(); }); for (const i of [2137, 2138]) p.c[i].el.dataset.nodirty = "1";
  },
  check: p => !p.get(1002) || num(p, 1003, 1, 480), apply: save };

// ---------------------------------------------------------------------------------------------- Read
const read = { name: "Read", key: "o50", ...art({ 2157: 5, 2158: 4, 2159: 8 }),
  init(p) {
    const D = "mailnews.mark_message_read.delay"; spin(p, 1030, 0, 999); spin(p, 2005, 50, 1000); p.c[2005].spin.step = 50;
    bind(p, [pref(1001, "mailnews.mark_message_read.auto", true), [1030, () => String(B(D) ? I(D + ".interval", 5) : 0), v => { prefs.setBoolPref(D, +v > 0); if (+v > 0) prefs.setIntPref(D + ".interval", +v); }],
      [2008, () => B("paneless.oe.expandThreads"), v => prefs.setBoolPref("paneless.oe.expandThreads", v)],
      [2030, () => { const l = news(); return l.length ? l.every(s => s.getBoolValue("notify.on")) : true; }, v => { for (const s of news()) s.setBoolValue("notify.on", v); }],
      [2005, () => String(news()[0]?.QueryInterface(Ci.nsINntpIncomingServer).maxArticles || I("mail.server.default.max_articles", 500)), v => { for (const s of news()) s.QueryInterface(Ci.nsINntpIncomingServer).maxArticles = +v; prefs.setIntPref("mail.server.default.max_articles", +v); }]]);
    p.set(2051, true).set(2135, true); p.enable([2051, 2135, 2009], false);           // always on in Thunderbird; "mark all read when leaving a newsgroup" does not exist
    const cb = p.c[2202].combo; cb.list = [["", "Default Color"], ...COLORS.slice(0, 15)]; swatches(cb); p.rows.push([2202, () => S("paneless.oe.watchColor"), v => prefs.setStringPref("paneless.oe.watchColor", v)]); p.set(2202, S("paneless.oe.watchColor")); p.rows.at(-1)[3] = p.get(2202);
    const up = () => { p.enable([1030, 3501], p.get(1001)); p.enable([2005, 3500], p.get(2030)); }; p.on([1001, 2030], up); up();
    p.on(1060, () => { child("font-reading"); }).on(2099, () => { child("options-intlread"); }); for (const i of [1060, 2099]) p.c[i].el.dataset.nodirty = "1";
  },
  check: p => (!p.get(1001) || num(p, 1030, 0, 999)) && (!p.get(2030) || num(p, 2005, 50, 1000)), apply: save };
export function intlread() { cap.help = true; const p = dialog("o146", { ok: () => true }); p.set(3500, "Unicode (UTF-8)"); p.c[3500].input.readOnly = true; p.enable(1002, false); }

// ---------------------------------------------------------------------------------------------- Receipts
const receipts = { name: "Receipts", key: "o233", ...art({ 2212: 25, 2172: 1, 2241: 26 }),
  init(p) {
    const M = "mail.mdn.report.", kind = () => (!B(M + "enabled", true) ? 0 : I(M + "other", 2) == 1 ? 2 : I(M + "other", 2) == 0 ? 0 : 1);
    bind(p, [pref(2205, "mail.receipt.request_return_receipt_on", false)]); const k = kind(); p.set([2207, 2208, 2209][k], true).set(2210, k == 2 ? I(M + "not_in_to_cc", 2) == 0 : true); p.k0 = [k, p.get(2210)].join();
    const up = () => p.enable([2210, 2211], p.get(2209)); p.on([2207, 2208, 2209], up); up(); p.enable([2206, 2234, 2232], false);          // S/MIME receipts do not exist in Thunderbird
  },
  apply(p) {
    save(p); const M = "mail.mdn.report.", k = [2207, 2208, 2209].findIndex(i => p.get(i)), now = [k, p.get(2210)].join(); if (now == p.k0) return; p.k0 = now;
    prefs.setBoolPref(M + "enabled", k > 0); if (k > 0) { const v = k == 1 ? 2 : 1; for (const x of ["outside_domain", "other"]) prefs.setIntPref(M + x, v); prefs.setIntPref(M + "not_in_to_cc", k == 2 && p.get(2210) ? 0 : v); }
  } };

// ---------------------------------------------------------------------------------------------- Send
const send = { name: "Send", key: "o52", ...art({ 2162: 3, 2163: 4, 2164: 5 }),
  init(p) {
    bind(p, [each(1006, mids, "doFcc", "mail.identity.default.fcc", true), pref(1036, "paneless.oe.sendNow", true), pref(1049, "mail.collect_email_address_outgoing", true), pref(1080, "mail.enable_autocomplete", true),
      each(1027, () => [...mids(), ...nids()], "autoQuote", "mail.identity.default.auto_quote", true), each(2091, mids, "composeHtml", "mail.identity.default.compose_html", true),
      [2095, () => { const l = nids(); return l.length ? l.every(i => i.composeHtml) : B("paneless.oe.newsHtml"); }, v => { prefs.setBoolPref("paneless.oe.newsHtml", v); for (const a of AC.accounts) if (a.incomingServer?.type == "nntp" && !a.incomingServer.getBoolValue("oe_own_format")) for (const i of a.identities) i.composeHtml = v; }]]);
    p.set(2090, !p.get(2091)).set(2094, !p.get(2095)); p.enable(1064, false);
    for (const [b, d] of [[2111, "options-intlsend"], [2089, "options-htmlset"], [2093, "options-htmlset"], [2088, "options-plainset"], [2092, "options-plainset"]]) { p.on(b, () => { child(d); }); p.c[b].el.dataset.nodirty = "1"; }
  }, apply: save };
export function intlsend() { cap.help = true; const p = dialog("o120", { ok: () => true }); p.c[1001].combo.list = ["Unicode (UTF-8)"]; p.enable([1001, 2199, 2122], false); }
const ENC = [["0", "None"], ["1", "Quoted Printable"]];
const wrapOk = p => num(p, 1038, 40, 998);
export function htmlset() {
  cap.help = true; const p = dialog("o105", { ok: () => { if (!wrapOk(p)) return false; save(p); } }); p.c[1015].combo.list = ENC; spin(p, 1038, 40, 998);
  bind(p, [[1015, () => (B("mail.strictly_mime") ? "1" : "0"), v => prefs.setBoolPref("mail.strictly_mime", v == "1")], pref(1063, "mail.compose.attach_http_images", false), [1038, () => String(I("mailnews.wraplength", 72)), v => prefs.setIntPref("mailnews.wraplength", +v)]]);
  p.set(1079, true); p.enable([1040, 1079], false);
}
export function plainset() {
  cap.help = true; const p = dialog("o106", { ok: () => { if (!wrapOk(p)) return false; save(p); } }); p.c[1015].combo.list = ENC; spin(p, 1038, 40, 998); p.set(1013, true); p.enable([1014, 1040], false); p.c[1011].combo.list = [">"]; p.set(1010, true); p.enable([1010, 1011], false);
  bind(p, [[1015, () => (B("mail.strictly_mime") ? "1" : "0"), v => prefs.setBoolPref("mail.strictly_mime", v == "1")], [1038, () => String(I("mailnews.wraplength", 72)), v => prefs.setIntPref("mailnews.wraplength", +v)]]);
}

// ---------------------------------------------------------------------------------------------- Compose
function cards() { const o = []; for (const d of MailServices.ab.directories) { if (d.isRemote && d.dirType != 102) continue; for (const c of d.childCards) if (!c.isMailList) o.push([d.UID + "/" + c.UID, c.displayName || c.primaryEmail || "(no name)", c]); } return o.sort((a, b) => a[1].localeCompare(b[1])); }
const compose = { name: "Compose", key: "o55", ...art({ 2180: 8, 2189: 23, 2192: 24 }),
  init(p) {
    p.enable([2177, 2185, 2183, 2181, 2186, 2184, 2182, 2188, 2187, 3504], false);        // no stationery in Thunderbird; one font for mail and news
    p.f = { face: S("msgcompose.font_face"), pt: HTML_PT[S("msgcompose.font_size", "3")] || 12, color: S("msgcompose.text_color", "#000000") };
    const show = () => { for (const i of [2178, 2179]) { p.text(i, `${p.f.pt} pt. ${{ "": "Arial", tt: "Courier New" }[p.f.face] ?? p.f.face.split(",")[0]}`, true); } p.c[2178].el.style.color = p.f.color; }; show(); p.c[2179].el.setAttribute("disabled", "true"); p.text(2183, ""); p.text(2184, "");
    p.on(2176, () => { const r = child("font", { face: { "": "Arial", tt: "Courier New" }[p.f.face] ?? p.f.face.split(",")[0], pt: p.f.pt, color: p.f.color, styles: false, effects: false, sizes: Object.values(HTML_PT) }).result; if (r) { p.f = { ...r, changed: true }; show(); p.sheet.setDirty(true); } }); p.c[2176].el.dataset.nodirty = "1";
    const list = cards(), names = [["", ""], ...list.map(c => [c[0], c[1]])]; p.cards = list;
    for (const [chk, cb, edit, ids, k] of [[2190, 2194, 2196, mids, "paneless.oe.vcard.mail"], [2191, 2195, 2197, nids, "paneless.oe.vcard.news"]]) {
      const l = ids(); p.c[cb].combo.list = names; let cur = S(k); if (!list.some(c => c[0] == cur)) cur = ""; p.set(cb, cur).set(chk, l.length > 0 && l.every(i => i.attachVCard)); p.enable(chk, l.length > 0);
      const up = () => { p.enable(cb, p.get(chk)); p.enable(edit, p.get(chk) && !!p.get(cb)); }; p.on(chk, up).on(cb, up); up(); p.c[edit].el.dataset.nodirty = "1";
      p.on(edit, () => { const c = list.find(x => x[0] == p.get(cb)); if (c) OE.run("contact.properties", window, { card: c[2] }); });
    }
    p.v0 = [2190, 2194, 2191, 2195].map(i => p.get(i)).join("\n");
  },
  check(p) { for (const [c, b] of [[2190, 2194], [2191, 2195]]) if (p.get(c) && !p.get(b)) { msg("Please select a business card."); p.focus(b); return false; } return true; },
  apply(p) {
    if (p.f.changed) { prefs.setStringPref("msgcompose.font_face", p.f.face); prefs.setStringPref("msgcompose.font_size", Object.keys(HTML_PT).find(k => HTML_PT[k] == p.f.pt) || "3"); prefs.setStringPref("msgcompose.text_color", p.f.color); if (p.f.color != "#000000") prefs.setBoolPref("msgcompose.default_colors", false); p.f.changed = false; }
    const v = [2190, 2194, 2191, 2195].map(i => p.get(i)).join("\n"); if (v == p.v0) return; p.v0 = v;
    for (const [chk, cb, ids, k] of [[2190, 2194, mids, "paneless.oe.vcard.mail"], [2191, 2195, nids, "paneless.oe.vcard.news"]]) { const c = p.cards.find(x => x[0] == p.get(cb)), on = p.get(chk) && !!c; prefs.setStringPref(k, p.get(cb) || ""); for (const i of ids()) { i.attachVCard = on; if (on) i.escapedVCard = encodeURIComponent(c[2].supportsVCard ? c[2].vCardProperties.toVCard() : c[2].translateTo("vcard")); } }
  } };

// ---------------------------------------------------------------------------------------------- Signatures
const signatures = { name: "Signatures", key: "o54", ...art({ 2166: 9, 2165: 5, 2170: 11 }), lists: { 1095: { header: false, icons: false, cols: [{ t: "", w: 110 }, { t: "", w: 110 }] } },
  init(p) {
    const o = p.o = loadSigs(), L = p.c[1095].list; let cur = null; p.s0 = JSON.stringify(o);
    p.set(1099, o.all).set(1100, o.noReply); p.c[1023].input.maxLength = 4096;
    const row = s => ({ cells: [s.name, s.def ? "Default signature" : ""], data: s }), dirty = () => p.sheet.setDirty(true);
    const fill = s => { L.items = o.list.map(row); L.select(L.items.find(r => r.data == s) || L.items[0] || null); if (!o.list.length) show(null); };
    const show = s => { cur = s; const f = !!s?.file; p.set(1021, !f).set(1022, f).set(1023, s?.text || "").set(1024, s?.path ? winPath(s.path) : ""); state(); };
    const state = () => { const f = p.get(1022), on = !!cur; p.enable([1099], o.list.length > 0); p.enable(1100, o.list.length > 0 && p.get(1099)); p.enable([1097, 1098, 1021, 1022, 1102], on); p.enable(1023, on && !f); p.enable([1024, 1025], on && f); p.enable(1101, on && !cur.def); };
    L.onselect = r => { if (r?.data !== cur) show(r?.data || null); }; p.c[1024].input.readOnly = true;
    p.on(1096, () => { let n = 1; while (o.list.some(s => s.name == "Signature #" + n)) n++; const s = { name: "Signature #" + n, file: false, text: "", path: "", accounts: [], def: !o.list.length }; o.list.push(s); if (o.list.length == 1) { p.set(1099, true); } fill(s); p.focus(1023); dirty(); });
    p.on(1097, () => { const i = o.list.indexOf(cur); o.list.splice(i, 1); if (cur.def && o.list[0]) o.list[0].def = true; cur = null; fill(o.list[Math.min(i, o.list.length - 1)]); dirty(); });
    p.on(1098, () => L.edit(L.current, 0, v => { if (v.trim() && v != cur.name) { cur.name = v.trim(); fill(cur); dirty(); } }));
    p.on([1021, 1022], () => { if (cur) cur.file = p.get(1022); state(); }); p.on(1099, state);
    p.c[1023].input.addEventListener("input", () => { if (cur) { cur.text = p.get(1023); cur.html = false; } });
    p.on(1101, () => { for (const s of o.list) s.def = s == cur; fill(cur); dirty(); });
    p.on(1102, () => { if (child("options-sigacc", { sig: cur, all: o }).result) dirty(); });
    p.on(1025, async () => { const f = Cc["@mozilla.org/filepicker;1"].createInstance(Ci.nsIFilePicker); f.init(window.browsingContext, "Open", Ci.nsIFilePicker.modeOpen); f.appendFilter("Text Files (*.txt)", "*.txt"); f.appendFilter("HTML Files (*.htm, *.html)", "*.htm; *.html"); f.appendFilters(Ci.nsIFilePicker.filterAll); if (await new Promise(r => f.open(r)) == Ci.nsIFilePicker.returnOK) { cur.path = f.file.path; p.set(1024, winPath(cur.path)); dirty(); } });
    for (const i of [1096, 1097, 1098, 1101, 1102, 1025]) p.c[i].el.dataset.nodirty = "1"; fill();
  },
  check(p) { for (const s of p.o.list) if (s.file && !s.path) { msg("Please enter the name of your signature file.\n\nThe file should be a text or HTML file."); return false; } else if (!s.file && !s.text.trim() && p.get(1099)) { msg("Please enter the text for your signature."); p.focus(1023); return false; } return true; },
  apply(p) { const o = p.o; o.all = p.get(1099) && o.list.length > 0; o.noReply = p.get(1100); const j = JSON.stringify(o); if (j != p.s0) { p.s0 = j; saveSigs(o); } } };
export function sigacc(a) {
  const p = dialog("o8", { lists: { 1103: { checks: true, cols: [{ t: "Account", w: 170 }, { t: "Type", w: 110 }] } }, ok: () => { for (const r of p.c[1103].list.items) { for (const s of a.all.list) s.accounts = (s.accounts || []).filter(k => k != r.data.key || (s != a.sig && !r.check)); if (r.check) a.sig.accounts.push(r.data.key); } a.result = true; } });
  setText(p.c[1104].el, `&Check the account(s) for which you would like to use signature '${a.sig.name}'. Only one signature may be selected for an account, and accounts with no signature will use the default signature.`);
  p.c[1103].list.items = AC.accounts.filter(x => ["imap", "pop3", "nntp"].includes(x.incomingServer?.type)).map(x => ({ cells: [x.incomingServer.prettyName, x.incomingServer.type == "nntp" ? "news" : "mail"], icon: ico(x.incomingServer.type == "nntp" ? "acct-101" : "acct-100"), check: (a.sig.accounts || []).includes(x.key), data: x }));
}

// ---------------------------------------------------------------------------------------------- Security
const REMOTE = "mailnews.message_display.disable_remote_image";
const security = { name: "Security", key: "o47", hide: [1108, 1107], ...art({ 2160: 15, 2161: 16 }),
  init(p) {
    const restricted = B(REMOTE, true); p.set(2143, restricted).set(2142, !restricted); p.r0 = restricted;
    p.on(2142, () => { if (!ask("In the Internet zone, pictures in messages are loaded from the Internet. The senders of junk mail can then see that you have read the message. Scripts in messages stay blocked in both zones.\n\nDo you want to use the Internet zone?", { icon: "warning", def: 1 })) { p.set(2143, true); } });
    const l = [...mids(), ...nids()], enc = i => i.encryptionPolicy == 2 || i.encryptionPolicy == 1; p.set(1053, l.length > 0 && l.filter(i => i.getCharAttribute("encryption_cert_name")).some(enc)).set(1052, l.some(i => i.signMail)); p.s0 = [p.get(1053), p.get(1052)].join();
    for (const [c, k, what] of [[1052, "signing_cert_name", "sign"], [1053, "encryption_cert_name", "encrypt"]]) p.on(c, () => { if (p.get(c) && !l.some(i => i.getCharAttribute(k))) { p.set(c, false); msg(`You cannot ${what} messages because you do not have a digital ID for this account.\n\nTo choose one, use Tools, Accounts, Properties, Security.`); } });
    p.on(2118, () => msg("A digital ID (S/MIME certificate) lets other people check that a message really comes from you and lets them send you encrypted messages.\n\nYou get one from a certification authority. Import the file you receive with Digital IDs, then select it for your account under Tools, Accounts, Properties, Security.\n\nOpenPGP keys, which Outlook Express 5 did not have, are under Tools, Accounts, Properties, Advanced, More.", { icon: "info" }));
    p.on(2112, () => window.openDialog("chrome://pippki/content/certManager.xhtml", "_blank", "chrome,centerscreen,resizable=yes,dialog=no,modal"));
    p.on(2117, () => msg("Digital IDs are issued by certification authorities, not by Outlook Express. Ask your company or a certification authority for an S/MIME certificate for your e-mail address.\n\nWhen you have the file (.p12 or .pfx), click Digital IDs to import it.", { icon: "info" }));
    p.on(1054, () => { child("options-advsec"); }); for (const i of [2118, 2112, 2117, 1054]) p.c[i].el.dataset.nodirty = "1";
  },
  apply(p) {
    const r = p.get(2143); if (r != p.r0) { prefs.setBoolPref(REMOTE, r); p.r0 = r; }
    const s = [p.get(1053), p.get(1052)].join(); if (s != p.s0) { p.s0 = s; for (const i of [...mids(), ...nids()]) { if (i.getCharAttribute("encryption_cert_name")) i.encryptionPolicy = p.get(1053) ? 2 : 0; if (i.getCharAttribute("signing_cert_name")) i.signMail = p.get(1052); } }
  } };
export function advsec() {       // Thunderbird always does these; shown, not offered as choices that would do nothing
  cap.help = true; const p = dialog("o4", { art: { 1093: strip("sec30", 0, 30) + ";width:30px", 1094: strip("sec30", 1, 30) + ";width:30px", 1106: strip("sec30", 6, 30) + ";width:32px" }, ok: () => true }); p.c[1069].combo.list = ["(Always strong encryption)"]; p.set(1058, true).set(1056, true).set(1068, true); const on = I("security.OCSP.enabled", 1) != 0; p.set(2203, on).set(2204, !on); p.enable([1069, 1058, 1056, 1059, 1068, 2203, 2204], false);
}

// ---------------------------------------------------------------------------------------------- Connection
const connection = { name: "Connection", key: "o49", ...art({ 2155: 2, 2156: 19 }), init(p) { p.enable([2087, 2097], false); p.on(2136, () => { child("options-lan"); }); p.c[2136].el.dataset.nodirty = "1"; } };
export function lan() {
  cap.help = true; const T = "network.proxy.", HIDE = [1561, 1473, 1464, 1474, 1465, 1475, 1466, 1560, 1584, 1612, 1548];
  const p = new Page(document.body, "i4452", { hide: HIDE }), dy = -(Y(237) - Y(154)); for (const i of [1, 2]) p.move(i, 0, dy); size(p.w, p.h + dy); title("Local Area Network (LAN) Settings");
  const type = I(T + "type", 5), sys = type == 5; p.set(1573, type == 4 || sys).set(1569, type == 2).set(1571, S(T + "autoconfig_url")).set(1570, type == 1).set(1460, S(T + "http")).set(1461, I(T + "http_port") || "").set(1119, !B(T + "allow_hijacking_localhost"));
  const up = () => { p.enable([1571, 1572], p.get(1569)); p.enable([1460, 1461, 1471, 1410, 1555, 1119], p.get(1570)); }; p.on([1569, 1570, 1573], up); p.on(1569, () => { if (p.get(1569)) { p.set(1573, false).set(1570, false); up(); } }).on(1573, () => { if (p.get(1573)) { p.set(1569, false).set(1570, false); up(); } }).on(1570, () => { if (p.get(1570)) { p.set(1569, false).set(1573, false); up(); } }); up();
  p.c[2].el.addEventListener("click", () => ui.cancel()); p.on(1555, () => { const r = child("options-proxies", { host: p.get(1460), port: p.get(1461), cur: p.adv }).result; if (r) { p.adv = r; p.set(1460, r.http[0]).set(1461, r.http[1]); } });
  p.c[1].el.addEventListener("click", () => {
    if (p.get(1569) && !/^(https?|file):\/\//.test(p.get(1571))) { msg("Please enter the address of the automatic configuration script, for example http://proxy.example.com/proxy.pac."); p.focus(1571); return; }
    if (p.get(1570) && (!p.get(1460).trim() || !(+p.get(1461) > 0 && +p.get(1461) < 65536))) { msg("Please enter the address and the port of the proxy server."); p.focus(1460); return; }
    const t = p.get(1569) ? 2 : p.get(1570) ? 1 : p.get(1573) ? (type == 4 ? 4 : 5) : 0; if (t != type) prefs.setIntPref(T + "type", t);
    if (t == 2) prefs.setStringPref(T + "autoconfig_url", p.get(1571).trim());
    if (t == 1) { const h = p.get(1460).trim(), n = +p.get(1461), a = p.adv || { same: B(T + "share_proxy_settings"), ssl: [S(T + "ssl"), I(T + "ssl_port")], socks: [S(T + "socks"), I(T + "socks_port")], no: S(T + "no_proxies_on") }; prefs.setStringPref(T + "http", h); prefs.setIntPref(T + "http_port", n); const s = !p.adv && !a.ssl[0] ? [h, n] : a.same ? [h, n] : a.ssl; prefs.setStringPref(T + "ssl", s[0]); prefs.setIntPref(T + "ssl_port", +s[1] || 0); prefs.setBoolPref(T + "share_proxy_settings", !!a.same); prefs.setStringPref(T + "socks", a.socks[0]); prefs.setIntPref(T + "socks_port", +a.socks[1] || 0); prefs.setStringPref(T + "no_proxies_on", a.no); }
    prefs.setBoolPref(T + "allow_hijacking_localhost", !p.get(1119)); close();
  });
}
export function proxies(a) {
  cap.help = true; const T = "network.proxy.", c = a.cur || { http: [a.host, a.port], ssl: [S(T + "ssl"), I(T + "ssl_port") || ""], socks: [S(T + "socks"), I(T + "socks_port") || ""], no: S(T + "no_proxies_on"), same: B(T + "share_proxy_settings") };
  const p = dialog("i1100", { ...art({ 1412: 15, 1413: 15 }), ok: () => { const v = (x, y) => [p.get(x).trim(), p.get(y)]; a.result = { http: v(1103, 1108), ssl: v(1105, 1109), socks: v(1112, 1113), no: p.get(1104).split(/[;,\s]+/).filter(Boolean).join(", "), same: p.get(1118) }; } });
  p.set(1103, a.host).set(1108, a.port).set(1105, c.ssl[0]).set(1109, c.ssl[1]).set(1112, c.socks[0]).set(1113, c.socks[1]).set(1104, (c.no || "").split(/,\s*/).join(";")).set(1118, c.same); p.enable([1106, 1110, 1107, 1111, 1116, 1117], false);
  const up = () => p.enable([1105, 1109, 1115], !p.get(1118)); p.on(1118, up); up();
}

// ---------------------------------------------------------------------------------------------- Spelling
const spell = () => Cc["@mozilla.org/spellchecker/engine;1"].getService(Ci.mozISpellCheckingEngine);
const spelling = { name: "Spelling", key: "o48", ...art({ 2167: 12, 2168: 13, 2169: 14 }),
  init(p) {
    bind(p, [pref(203, "mail.SpellCheckBeforeSend", false)]); p.set(202, true).set(205, true).set(207, true).set(208, true); p.enable([202, 204, 205, 206, 207, 208], false);        // what Thunderbird's spelling checker does, not adjustable
    const names = new Intl.DisplayNames(["en-US"], { type: "language", languageDisplay: "standard" }); let l = []; try { l = spell().getDictionaryList(); } catch (e) {}
    const cb = p.c[215].combo; cb.list = l.length ? l.map(d => [d, names.of(d.replace(/_/g, "-"))]).sort((a, b) => a[1].localeCompare(b[1])) : ["(None)"]; const cur = S("spellchecker.dictionary").split(",")[0]; p.set(215, l.includes(cur) ? cur : l.includes("en-US") ? "en-US" : l[0]); p.l0 = p.get(215); p.enable(215, l.length > 0);
    p.on(216, () => { child("options-custdic"); }); p.c[216].el.dataset.nodirty = "1";
  }, apply(p) { save(p); if (p.get(215) != p.l0) { p.l0 = p.get(215); prefs.setStringPref("spellchecker.dictionary", p.l0); } } };
export function custdic() {      // Outlook Express opened its word list in Notepad; the list here belongs to Thunderbird, so it is edited in place
  const D = Cc["@mozilla.org/spellchecker/personaldictionary;1"].getService(Ci.mozIPersonalDictionary), W = 300, H = 236; size(W, H); title("Edit Custom Dictionary");
  const mk = (t, x, y, w, def) => { const b = px(el("button", "abs" + (def ? " default" : ""), document.body, { type: "button" }), x, y, w, 23); setText(el("span", "", b), t); return b; };
  setText(px(el("div", "st abs", document.body), 11, 11, 200, 13), "&Word:"); const e = px(el("input", "ed abs", document.body, { type: "text" }), 11, 27, 197, 20), L = new ListView(document.body, { header: false, icons: false }); px(L.el, 11, 54, 197, 171); L.el.classList.add("abs");
  const words = () => { const o = [], w = D.wordList; while (w.hasMore()) o.push(w.getNext()); return o.sort((a, b) => a.localeCompare(b)); }, fill = () => { L.items = words().map(w => ({ cells: [w] })); up(); };
  const add = mk("&Add", 216, 26, 75), del = mk("&Remove", 216, 54, 75), ok = mk("Close", 216, 202, 75, true), up = () => { add.disabled = !e.value.trim() || /\s/.test(e.value.trim()); add.toggleAttribute("disabled", add.disabled); del.disabled = !L.current; del.toggleAttribute("disabled", del.disabled); };
  e.addEventListener("input", up); L.onselect = up; add.addEventListener("click", () => { D.addWord(e.value.trim()); D.save(); e.value = ""; fill(); e.focus(); }); del.addEventListener("click", () => { D.removeWord(L.current.cells[0]); D.save(); fill(); }); ok.addEventListener("click", () => close()); fill();
}

// ---------------------------------------------------------------------------------------------- Maintenance
const LOGS = { 2096: ["mailnews.smtp.loglevel", "mailnews.pop3.loglevel"], 2079: ["mailnews.nntp.loglevel"], 2119: ["logging.IMAP"] };
const logFile = () => PathUtils.join(PathUtils.profileDir, "Imap4.log");
const maintenance = { name: "Maintenance", key: "o53", text: { 3502: "MB of wasted space" }, ...art({ 2153: 20, 2152: 21 }),
  init(p) {
    const keep = s => { try { return s.retentionSettings; } catch (e) { return null; } }, r0 = news().map(keep).find(Boolean); spin(p, 2062, 1, 999); spin(p, 2071, 1, 9999); p.c[2071].spin.step = 10;
    bind(p, [[1004, () => { const l = servers("imap", "pop3", "none"); return l.length > 0 && l.every(s => s.emptyTrashOnExit); }, v => { for (const s of servers("imap", "pop3", "none")) s.emptyTrashOnExit = v; }],
      [2134, () => { const l = servers("imap"); return l.length > 0 && l.every(s => s.QueryInterface(Ci.nsIImapIncomingServer).cleanupInboxOnExit); }, v => { for (const s of servers("imap")) s.QueryInterface(Ci.nsIImapIncomingServer).cleanupInboxOnExit = v; }],
      pref(2145, "mail.prompt_purge_threshold", true), [2071, () => String(I("mail.purge_threshold_mb", 500)), v => prefs.setIntPref("mail.purge_threshold_mb", +v)]]);
    p.set(2061, r0?.retainByPreference == Ci.nsIMsgRetentionSettings.nsMsgRetainByAge).set(2062, r0?.daysToKeepHdrs || 5); p.r0 = [p.get(2061), p.get(2062)].join();
    p.enable(2134, servers("imap").length > 0); p.enable(2061, news().length > 0); p.enable(2066, false);
    p.set(2096, /^(All|Debug)$/.test(S("mailnews.smtp.loglevel"))).set(2079, /^(All|Debug)$/.test(S("mailnews.nntp.loglevel"))).set(2119, I("logging.IMAP") > 0); p.enable(2198, false); p.g0 = [2096, 2079, 2119].map(i => p.get(i)).join();
    for (const [i, f] of [[2096, "Pop3.log and Smtp.log"], [2079, "InetNews.log"], [2119, "Imap4.log"]]) p.c[i].label.dataset.help = `Records the conversation with the server in ${f} in the store folder.`;
    const up = () => { p.enable([2071, 3501, 3502], p.get(2145)); p.enable([2062, 3500], !p.c[2061].input.disabled && p.get(2061)); }; p.on([2145, 2061], up); up();
    p.on(2067, () => { child("options-cleanup", { owner: own() }); }).on(1065, () => { child("options-store"); }); for (const i of [2067, 1065]) p.c[i].el.dataset.nodirty = "1";
  },
  check: p => (!p.get(2145) || num(p, 2071, 1, 9999)) && (p.c[2061].input.disabled || !p.get(2061) || num(p, 2062, 1, 999)),
  apply(p) {
    save(p); const r = [p.get(2061), p.get(2062)].join(); if (r != p.r0 && !p.c[2061].input.disabled) { p.r0 = r; for (const s of news()) { const t = s.retentionSettings; t.retainByPreference = p.get(2061) ? Ci.nsIMsgRetentionSettings.nsMsgRetainByAge : Ci.nsIMsgRetentionSettings.nsMsgRetainAll; t.daysToKeepHdrs = +p.get(2062); s.retentionSettings = t; } }
    const g = [2096, 2079, 2119].map(i => p.get(i)).join(); if (g == p.g0) return; p.g0 = g;
    for (const i of [2096, 2079]) for (const k of LOGS[i]) p.get(i) ? prefs.setStringPref(k, "All") : prefs.clearUserPref(k);
    if (p.get(2119)) { prefs.setCharPref("logging.config.LOG_FILE", logFile()); prefs.setBoolPref("logging.config.clear_on_startup", false); prefs.setBoolPref("logging.config.sync", true); prefs.setIntPref("logging.IMAP", 4); } else if (I("logging.IMAP")) { prefs.clearUserPref("logging.IMAP"); prefs.clearUserPref("logging.config.LOG_FILE"); prefs.clearUserPref("logging.config.clear_on_startup"); prefs.clearUserPref("logging.config.sync"); }
    const f = [[2096, "Pop3.log, Smtp.log"], [2079, "InetNews.log"], [2119, "Imap4.log"]].filter(x => p.get(x[0])).map(x => x[1]).join(", ");
    if (f) msg(`Outlook Express now records its conversation with the servers in this folder:\n${winPath(PathUtils.profileDir)}\n\nFiles: ${f}. They can contain parts of your messages. Turn the log off when you no longer need it.`, { icon: "info" });
  } };
export function store() { const p = dialog("o7", { ok: () => true }); p.set(1066, winPath(PathUtils.profileDir)); p.enable(1067, false); }

// ---------------------------------------------------------------------------------------------- Clean Up Now
export function cleanup(a) {
  let f = null; const p = dialog("o86", { ok: () => true }), KB = n => Math.ceil(n / 1024).toLocaleString("en-US") + "KB", all = x => [x, ...x.descendants];
  const list = () => (f ? all(f) : AC.accounts.map(x => x.incomingServer?.rootFolder).filter(Boolean).flatMap(all)), real = l => l.filter(x => !x.isServer && !x.getFlag(Ci.nsMsgFolderFlags.Virtual));
  const show = () => { let sz = 0, w = 0; for (const x of real(list())) { try { sz += Math.max(0, x.sizeOnDisk); w += x.expungedBytes; } catch (e) {} } p.set(2174, f ? (f.isServer ? f.server.prettyName : f.localizedName) : "Outlook Express"); p.set(2053, KB(sz)).set(2054, KB(w)); const net = !!f && ["imap", "nntp"].includes(f.server.type); p.enable([2055, 2060, 2121], net); }; show();
  p.on(2175, async () => { const r = child("folders-choose", { title: "Outlook Express", text: "Select the folder to clean up:", folder: f, any: true, root: true }); if (r.result !== undefined) { f = r.result; show(); } });
  const busy = on => document.documentElement.toggleAttribute("busy", on), W = () => a.owner?.msgWindow || null;
  const compact = async l => { busy(true); for (const x of l) if (x.expungedBytes > 0 || x.server.type == "imap") await new Promise(r => { try { x.compact({ OnStartRunningUrl() {}, OnStopRunningUrl() { r(); } }, W()); setTimeout(r, 20000); } catch (e) { r(); } }); busy(false); show(); };
  p.on(2059, () => compact(real(list())));
  p.on(2055, async () => { if (!ask("This removes the downloaded message bodies from this computer. The messages stay on the server.\n\nDo you want to continue?", { def: 1 })) return; const l = real(list()); for (const x of l) { try { const db = x.msgDatabase; for (const h of db.enumerateMessages()) if (h.flags & Ci.nsMsgMessageFlags.Offline) db.markOffline(h.messageKey, false, null); db.commit(1); } catch (e) { OE.log("remove bodies: " + e); } } await compact(l); });
  const reset = async q => { if (!ask(q, { def: 1 })) return; busy(true); const fp = a.owner?.document.getElementById("tabmail")?.currentAbout3Pane?.folderPane; for (const x of real(list())) { try { await fp.rebuildFolderSummary(x); } catch (e) { OE.log("reset: " + e); } } busy(false); show(); };
  p.on(2060, () => reset("This deletes the headers and message bodies kept on this computer. The messages stay on the server and are listed again when you open the folder.\n\nDo you want to continue?"));
  p.on(2121, () => reset("This deletes the headers and message bodies kept on this computer and downloads the headers again.\n\nDo you want to continue?"));
}

export async function main() {
  cap.help = true;
  const sh = new Sheet({ title: "Options", w: 275, h: 210, rows: [[6, 7, 8, 9], [0, 1, 2, 3, 4, 5]], pages: [general, read, receipts, send, compose, signatures, spelling, security, connection, maintenance], applied: () => { AC.saveAccountInfo(); Services.obs.notifyObservers(null, "paneless-oe-options"); } });
  // everything Thunderbird can do beyond Outlook Express 5
  const b = px(el("button", "abs", document.body, { type: "button" }), 6, sh.H - 30, 75, 23); setText(el("span", "", b), "Ad&vanced..."); b.dataset.help = "Opens all settings of the mail program behind Outlook Express, including those that Outlook Express 5 did not have.";
  b.addEventListener("click", () => { if (sh.dirty && !ask("Your changes on these pages have not been saved. Do you want to discard them?", { def: 1 })) return; const w = own(); close(); w.openPreferencesTab?.() ?? w.openOptionsDialog?.(); w.focus(); });
  await sh.open(arg.page || 0);
}
