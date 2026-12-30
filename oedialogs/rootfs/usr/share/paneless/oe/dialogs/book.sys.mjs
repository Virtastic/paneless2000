// PANELESS Address Book: contacts, groups and folders of the Windows Address Book on top of Thunderbird's own address books (nsIAbDirectory).
// Nothing is stored outside them: a contact is a vCard in Thunderbird, a group is a mailing list, a folder is an address book.
const { MailServices } = ChromeUtils.importESModule("resource:///modules/MailServices.sys.mjs");
const { AddrBookCard } = ChromeUtils.importESModule("resource:///modules/AddrBookCard.sys.mjs");
const { VCardPropertyEntry } = ChromeUtils.importESModule("resource:///modules/VCardUtils.sys.mjs");
const { OE } = ChromeUtils.importESModule("chrome://paneless-oe/content/oe.sys.mjs");
/** name of the identity in use; its contacts are "<name>'s Contacts" */
export const who = () => OE.identityName?.() || "Main Identity";
const ab = MailServices.ab, SHARED = "paneless.oe.sharedContacts";
export const PERSONAL = "jsaddrbook://abook.sqlite", COLLECTED = "jsaddrbook://history.sqlite";
const all = () => [...ab.directories];

export const main = () => all().find(d => d.URI == PERSONAL) || all().find(d => !d.readOnly && !d.isRemote);
/** "Shared Contacts" becomes a real address book when the first contact is put there */
export const shared = () => all().find(d => d.UID == Services.prefs.getStringPref(SHARED, "")) || null;
export function makeShared() { const s = shared(); if (s) return s; const id = ab.newAddressBook("Shared Contacts", "", Ci.nsIAbManager.JS_DIRECTORY_TYPE), d = ab.getDirectoryFromId(id); Services.prefs.setStringPref(SHARED, d.UID); return d; }
export const isLdap = d => d.dirType == Ci.nsIAbManager.LDAP_DIRECTORY_TYPE, isOnline = d => d.dirType == Ci.nsIAbManager.CARDDAV_DIRECTORY_TYPE;
/** folders below "Main Identity's Contacts": every other address book; the collected addresses only once there are some */
export const folders = () => all().filter(d => d != main() && d.UID != main()?.UID && d.UID != shared()?.UID && !isLdap(d) && !(d.URI == COLLECTED && !d.childCardCount));
export const servers = () => all().filter(isLdap);
export const books = () => [main(), ...(shared() ? [shared()] : []), ...folders()].filter(Boolean);
export const people = d => (d ? d.childCards.filter(c => !c.isMailList) : []);
export const groups = d => (d && !d.isMailList ? d.childNodes.filter(n => n.isMailList) : []);
export const fixed = d => !d || d.URI == PERSONAL || d.URI == COLLECTED || d.UID == shared()?.UID;
export const dirOf = card => all().find(d => d.UID == card.directoryUID) || all().find(d => !d.isRemote && d.hasCard(card)) || null;
export const listOf = card => ab.getDirectory(card.mailListURI);
export const label = d => (d.UID == main()?.UID ? `${who()}'s Contacts` : d.dirName);
export function newFolder(name) { return ab.getDirectoryFromId(ab.newAddressBook(name, "", Ci.nsIAbManager.JS_DIRECTORY_TYPE)); }
export const removeFolder = d => ab.deleteAddressBook(d.URI);

/* ---- one contact as the property sheet shows it */
const types = e => [e.params.type || []].flat().map(t => String(t).toLowerCase());
const has = (e, yes, no = []) => yes.every(t => types(e).includes(t)) && !no.some(t => types(e).includes(t));
const TEL = { homePhone: [["home"], ["fax", "cell", "pager"]], homeFax: [["home", "fax"]], mobile: [["cell"]], workPhone: [["work"], ["fax", "cell", "pager"]], workFax: [["fax"], ["home"]], pager: [["pager"]] };
const TELTYPE = { homePhone: "home", homeFax: ["home", "fax"], mobile: "cell", workPhone: "work", workFax: "fax", pager: "pager" };
const X = { office: "x-office", ipPhone: "x-ip-phone", spouse: "x-spouse", children: "x-children", meetings: "x-conferencing" };      // kept in the vCard; Thunderbird leaves unknown fields alone
const flat = v => (Array.isArray(v) ? v.join("\n") : v ?? "");
const tel = v => String(v ?? "").replace(/^tel:/i, "");
const find = (vp, name, fn) => vp.getAllEntries(name).find(fn);
const kind = (e, k) => (k == "home" ? has(e, ["home"]) : has(e, ["work"]) || !has(e, ["home"]));
const ADR = ["street", "city", "state", "zip", "country"], AI = { street: 2, city: 3, state: 4, zip: 5, country: 6 };

export function read(card) {
  const vp = card.vCardProperties, n = vp.getFirstValue("n") || [], f = { title: flat(n[3]), first: flat(n[1]), middle: flat(n[2]), last: flat(n[0]), display: vp.getFirstValue("fn") || "", nick: flat(vp.getFirstValue("nickname")) };
  f.emails = vp.getAllEntriesSorted("email").map((e, i) => ({ v: e.value, def: i == 0 }));
  for (const k in TEL) f[k] = tel(find(vp, "tel", e => has(e, ...TEL[k]))?.value);
  if (!f.homePhone) f.homePhone = tel(find(vp, "tel", e => !types(e).some(t => ["work", "fax", "cell", "pager", "home"].includes(t)))?.value);
  for (const k of ["home", "work"]) {
    const a = find(vp, "adr", e => kind(e, k)), v = a?.value || []; f[k] = {}; for (const p of ADR) f[k][p] = flat(v[AI[p]]); f[k].def = a?.params.pref == "1";
    f[k].web = find(vp, "url", e => kind(e, k))?.value || "";
  }
  const org = [vp.getFirstValue("org") || []].flat(); f.company = org[0] || ""; f.department = org[1] || ""; f.job = vp.getFirstValue("title") || "";
  f.gender = [vp.getFirstValue("gender") || ""].flat()[0] || ""; f.birthday = vp.getFirstValue("bday") || ""; f.anniversary = vp.getFirstValue("anniversary") || ""; f.notes = vp.getFirstValue("note") || "";
  for (const k in X) f[k] = vp.getFirstValue(X[k]) || ""; f.children = f.children ? String(f.children).split("\n") : []; f.meetings = f.meetings ? String(f.meetings).split("\n") : [];
  return f;
}
/** writes the changed fields only; everything else in the vCard (photo, other numbers, unknown fields) stays */
export function write(card, f) {
  const vp = card.vCardProperties, was = read(card), same = (a, b) => JSON.stringify(a) == JSON.stringify(b);
  const one = (name, value, type = "text", params = {}, pick = () => true) => { const e = find(vp, name, pick), empty = Array.isArray(value) ? !value.flat().some(Boolean) : !value; if (e) { if (empty) vp.removeEntry(e); else e.value = value; } else if (!empty) vp.addEntry(new VCardPropertyEntry(name, params, type, value)); };
  if (!["title", "first", "middle", "last"].every(k => same(f[k], was[k]))) { const o = vp.getFirstValue("n") || []; one("n", [f.last, f.first, f.middle, f.title, o[4] || ""]); }
  if (f.display != was.display) one("fn", f.display); if (f.nick != was.nick) one("nickname", f.nick);
  if (!same(f.emails, was.emails)) {
    const old = vp.getAllEntries("email"); for (const e of old) vp.removeEntry(e);
    for (const m of f.emails) { const e = old.find(o => o.value.toLowerCase() == m.v.toLowerCase())?.clone() || new VCardPropertyEntry("email", {}, "text", m.v); e.value = m.v; if (m.def) e.params.pref = "1"; else delete e.params.pref; vp.addEntry(e); }
  }
  for (const k in TEL) if (f[k] !== was[k]) one("tel", f[k], "text", { type: TELTYPE[k] }, e => has(e, ...TEL[k]) || (k == "homePhone" && !types(e).some(t => ["work", "fax", "cell", "pager", "home"].includes(t))));
  for (const k of ["home", "work"]) {
    const a = find(vp, "adr", e => kind(e, k)), v = a ? a.value.slice() : ["", "", "", "", "", "", ""];
    if (ADR.some(p => f[k][p] !== was[k][p])) { for (const p of ADR) v[AI[p]] = p == "street" && f[k][p].includes("\n") ? f[k][p].split("\n") : f[k][p]; one("adr", v, "text", { type: k }, e => kind(e, k)); }
    if (f[k].web != was[k].web) one("url", f[k].web, "uri", { type: k }, e => kind(e, k));
  }
  if (f.home.def != was.home.def || f.work.def != was.work.def) for (const e of vp.getAllEntries("adr")) { if (f[kind(e, "home") ? "home" : "work"].def) e.params.pref = "1"; else delete e.params.pref; }
  if (f.company != was.company || f.department != was.department) { const o = [vp.getFirstValue("org") || []].flat(), v = [f.company, f.department, ...o.slice(2)]; one("org", v.slice(1).some(Boolean) ? v : v[0]); }
  if (f.job != was.job) one("title", f.job); if (f.gender != was.gender) one("gender", f.gender); if (f.notes != was.notes) one("note", f.notes);
  if (f.birthday != was.birthday) one("bday", f.birthday, "date"); if (f.anniversary != was.anniversary) one("anniversary", f.anniversary, "date");
  for (const k in X) { const v = Array.isArray(f[k]) ? f[k].join("\n") : f[k], o = Array.isArray(was[k]) ? was[k].join("\n") : was[k]; if (v != o) one(X[k], v); }
  return card;
}
export const newCard = () => new AddrBookCard();
/** saves a new or changed contact; returns the stored card */
export function save(card, f, dir) { write(card, f); if (card.directoryUID) { const d = dirOf(card); d.modifyCard(card); return card; } return (dir || main()).addCard(card); }
export const shown = card => card.displayName || [card.firstName, card.lastName].filter(Boolean).join(" ") || card.primaryEmail || "";
export function find1(email) { if (!email) return null; for (const d of books()) { try { const c = d.cardForEmailAddress(email); if (c) return c; } catch (e) {} } return null; }
/** adds a person met in a message; returns the card that now exists */
export function addPerson(name, email, dir) { const old = find1(email); if (old) return { card: old, old: true }; const f = read(newCard()); f.display = name || email; const p = (name || "").replace(/^(.*?),\s*(.*)$/, "$2 $1").trim().split(/\s+/); if (name && !name.includes("@")) { f.first = p.length > 1 ? p.slice(0, -1).join(" ") : p[0]; f.last = p.length > 1 ? p.at(-1) : ""; } f.emails = [{ v: email, def: true }]; return { card: save(newCard(), f, dir), old: false }; }

/* ---- groups */
export function saveGroup(list, dir, g) {
  if (!list) { const l = Cc["@mozilla.org/addressbook/directoryproperty;1"].createInstance(Ci.nsIAbDirectory); l.isMailList = true; l.dirName = g.name; l.listNickName = ""; l.description = g.notes || ""; list = dir.addMailList(l); }
  else { list.dirName = g.name; list.description = g.notes || ""; list.editMailListToDatabase(null); }
  const now = list.childCards, home = dir || ab.getDirectory(list.URI.replace(/\/[^/]*$/, "")), gone = now.filter(c => !g.members.some(m => m.UID == c.UID)); if (gone.length) list.deleteCards(gone);
  for (const m of g.members) if (!now.some(c => c.UID == m.UID)) list.addCard(m.directoryUID && home.hasCard(m) ? m : m.directoryUID ? home.addCard(copy(m)) : m.fresh ? home.addCard(m) : m);
  return list;
}
export function copy(card) { const c = new AddrBookCard(), vp = c.vCardProperties; for (const e of card.vCardProperties.entries) if (!["version", "uid"].includes(e.name)) { for (const o of vp.getAllEntries(e.name)) if (e.name == "fn" || e.name == "n") vp.removeEntry(o); vp.addEntry(new VCardPropertyEntry(e.name, { ...e.params }, e.type, structuredClone(e.value))); } return c; }
/** moves contacts (not groups) to another folder */
export function move(cards, to) { for (const c of cards) { if (c.isMailList || c.directoryUID == to.UID) continue; const from = dirOf(c); to.addCard(copy(c)); if (from && !from.readOnly) from.deleteCards([c]); } }
export function remove(cards) { for (const c of cards) { if (c.isMailList) ab.deleteAddressBook(c.mailListURI); else dirOf(c)?.deleteCards([c]); } }
/** what a To: line needs: "Name <address>"; Thunderbird expands a group when the message is sent */
export const mime = card => (card.isMailList ? (l => MailServices.headerParser.makeMimeAddress(l.dirName, l.description || l.dirName))(listOf(card)) : MailServices.headerParser.makeMimeAddress(shown(card), card.primaryEmail));
export const groupsOf = card => books().flatMap(groups).filter(l => l.childCards.some(c => c.UID == card.UID)).map(l => l.dirName);
/** the yellow tip of the list, line for line as the Windows Address Book writes it */
export function tip(card) {
  if (card.isMailList) return [card.displayName, "Group Members:", ...listOf(card).childCards.map(c => "  " + shown(c))].join("\n");
  const f = read(card), o = [shown(card)], part = (k, t, ph, fx, more = []) => { const a = f[k], l = [...more]; if (ADR.some(p => a[p])) l.push("  Address:", ...a.street.split("\n").filter(Boolean).map(s => "    " + s), ...[[a.city, a.state, a.zip].filter(Boolean).join(" "), a.country].filter(Boolean).map(s => "    " + s)); if (ph) l.push("  Phone: " + ph); if (fx) l.push("  Fax: " + fx); if (k == "home" && f.mobile) l.push("  Mobile: " + f.mobile); if (a.web) l.push("  Web Page: " + a.web); if (l.length) o.push(t, ...l); };
  if (f.emails.length) o.push("E-mail Address(es):", ...f.emails.map(e => "  " + e.v));
  part("home", "Personal Information:", f.homePhone, f.homeFax); part("work", "Business Information:", f.workPhone, f.workFax, [f.company, f.job, f.department].filter(Boolean).map(s => "  " + s));
  return o.join("\n");
}
export function watch(fn) {
  const T = ["addrbook-contact-created", "addrbook-contact-updated", "addrbook-contact-deleted", "addrbook-list-created", "addrbook-list-updated", "addrbook-list-deleted", "addrbook-list-member-added", "addrbook-list-member-removed", "addrbook-directory-created", "addrbook-directory-updated", "addrbook-directory-deleted", "addrbook-directory-synced"];
  for (const t of T) Services.obs.addObserver(fn, t); return () => { for (const t of T) Services.obs.removeObserver(fn, t); };
}

/* ---- online contacts (Google): Thunderbird's own CardDAV support with the sign-in the mail account already has */
export const hasOnline = host => { try { return !!ChromeUtils.importESModule("resource:///modules/OAuth2Providers.sys.mjs").OAuth2Providers.getHostnameDetails(host, "carddav"); } catch (e) { return false; } };
/** mail accounts signed in on a Web page whose provider also has contacts, and that have no address book yet */
export const onlineAccounts = () => MailServices.accounts.accounts.map(a => a.incomingServer).filter(s => s && s.authMethod == Ci.nsMsgAuthMethod.OAuth2 && hasOnline(s.hostname) && !all().some(d => d.getStringValue("carddav.username", "") == s.username)).map(s => ({ email: s.username, host: s.hostname }));
export async function addOnline(email, name) {
  const { RemoteAddressBookUtils } = ChromeUtils.importESModule("resource:///modules/accountcreation/RemoteAddressBookUtils.sys.mjs"), l = await RemoteAddressBookUtils.getAddressBooksForAccount(email, "", "https://" + email.split("@")[1]), o = [];
  for (const b of l) { if (b.existing) continue; const d = await b.create(), n = l.length > 1 ? `${name} - ${b.name}` : name; d.dirName = n; o.push(d); } return o;
}
