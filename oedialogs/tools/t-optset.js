// changes settings on every page like a user, applies, and reads Thunderbird's preferences and accounts back
const o = {}, P = Services.prefs, before = {}, keys = P.getChildList("").filter(k => P.prefHasUserValue(k)); const get = k => { switch (P.getPrefType(k)) { case P.PREF_BOOL: return P.getBoolPref(k); case P.PREF_INT: return P.getIntPref(k); case P.PREF_STRING: return P.getStringPref(k); } return undefined; };
for (const k of P.getChildList("")) before[k] = get(k);
await closeAll(); run("tools.options", {}); let w = await dlg(); await sleep(500); o.compactDefault = get("mail.prompt_purge_threshold");
press(w, "OK"); await sleep(500); o.untouched = P.getChildList("").filter(k => before[k] !== get(k) && !/^(app\.|toolkit\.|browser\.|datareporting|services|calendar|extensions|idle|storage|security\.sandbox|places)/.test(k));   // OK without a change must write nothing
run("tools.options", {}); w = await dlg(); await sleep(500);
let p = await go(w, "General"); chg(p, 2098, true); chg(p, 2144, false); chg(p, 1002, true); chg(p, 1003, "15"); chg(p, 2124, true); o.shell = [p.get(2139), p.c[2137].el.disabled];
p = await go(w, "Read"); chg(p, 1030, "2"); chg(p, 2008, true); chg(p, 2202, "#FF0000"); chg(p, 2005, "300");
p = await go(w, "Receipts"); chg(p, 2205, true); chg(p, 2209, true);
p = await go(w, "Send"); chg(p, 1006, false); chg(p, 1036, false); chg(p, 1027, false); chg(p, 2090, true); chg(p, 2095, true);
p = await go(w, "Signatures"); press(w, "New"); await sleep(200); p.c[1023].input.value = "Alex Morgan\nExample Ltd"; fire(p.c[1023].input, "input"); await sleep(100);
press(w, "New"); await sleep(200); p.c[1023].input.value = "Second"; fire(p.c[1023].input, "input"); o.sigrows = p.c[1095].list.items.map(r => r.cells.join("/")); press(w, "Rename"); await sleep(200); const e = w.document.querySelector(".lve"); e.value = "Short"; e.dispatchEvent(new w.KeyboardEvent("keydown", { key: "Enter", bubbles: true })); await sleep(200);
press(w, "Advanced..."); await sleep(100);
o.note = dlgs().length; const sa = dlgs().filter(x => x != w).at(-1); if (sa) { o.sigacc = [sa.document.title, page(sa).c[1103].list.items.map(r => r.cells.join("/"))]; const L = page(sa).c[1103].list; const n = L.items.findIndex(r => r.cells[1] == "news"); L.toggle(L.items[n]); press(sa, "OK"); await sleep(300); }
chg(p, 1099, true);
p = await go(w, "Spelling"); chg(p, 203, true);
p = await go(w, "Security"); w.setTimeout(() => p.c[2142].input.click(), 0); let b = await box(); o.zone = boxText(b).slice(0, 60); press(b, "No"); await sleep(300); o.zoneAfterNo = [p.get(2143), P.getBoolPref("mailnews.message_display.disable_remote_image")]; w.setTimeout(() => p.c[1052].input.click(), 0); b = await box(); o.sign = boxText(b).slice(0, 60); press(b, "OK"); await sleep(300);
p = await go(w, "Maintenance"); chg(p, 1004, true); chg(p, 2061, true); chg(p, 2062, "7"); chg(p, 2145, true); chg(p, 2071, "250");
press(w, "Apply"); await sleep(700); o.boxes = boxes().map(boxText);
const A = MailServices.accounts.accounts, m = A.find(a => a.incomingServer.type == "pop3" || a.incomingServer.type == "imap"), n = A.filter(a => a.incomingServer.type == "nntp"), i = m.defaultIdentity, ni = n[0]?.defaultIdentity;
o.server = { biff: m.incomingServer.doBiff, min: m.incomingServer.biffMinutes, start: m.incomingServer.loginAtStartUp, trash: m.incomingServer.emptyTrashOnExit }; o.ident = { fcc: i.doFcc, quote: i.autoQuote, html: i.composeHtml, sig: i.htmlSigText, rep: i.sigOnReply, nhtml: ni?.composeHtml, nsig: n.map(x => x.defaultIdentity.htmlSigText) };
if (n[0]) { const r = n[0].incomingServer.retentionSettings; o.news = [r.retainByPreference, r.daysToKeepHdrs, n[0].incomingServer.QueryInterface(Ci.nsINntpIncomingServer).maxArticles]; }
o.changed = Object.fromEntries(P.getChildList("").filter(k => before[k] !== get(k) && /^(mail\.(mdn|receipt|purge|prompt|Spell|enable|collect)|mailnews\.(mark|wrap|mess)|paneless|spell|msgcompose|network\.proxy)/.test(k)).map(k => [k, get(k)]));
await closeAll(); return o;
