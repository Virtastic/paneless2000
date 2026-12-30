// Message rules: Outlook Express 5 wording on top of Thunderbird's own filters (the files stay Thunderbird's msgFilterRules.dat).
// Outlook Express rules apply to all mail accounts, Thunderbird keeps one filter list per account: a rule is written to every
// list it applies to and shown once. Rules made in Thunderbird's editor that have no OE wording are kept untouched ("foreign").
import { MailServices } from "resource:///modules/MailServices.sys.mjs";
const A = Ci.nsMsgSearchAttrib, O = Ci.nsMsgSearchOp, T = Ci.nsMsgFilterAction, FT = Ci.nsMsgFilterType, P = Ci.nsMsgPriority;
export const BLOCK = "Blocked Senders", LISTTERM = "paneless-oe@local#list";
const LISTS = { from: A.Sender, subject: A.Subject, body: A.Body, to: A.To, cc: A.CC, tocc: A.ToOrCC };
const line = { from: "From", to: "To", cc: "CC", tocc: "To or CC", subject: "Subject" }, noun = { from: "people", to: "people", cc: "people", tocc: "people", subject: "specific words", body: "specific words" };
export const PEOPLE = new Set(["from", "to", "cc", "tocc"]);
/** how the values of one line are joined: "does not contain 'a' or 'b'" means neither of them */
const inner = c => c.not ? !c.all : !!c.all;
const where = k => k == "body" ? "Where the message body" : `Where the ${line[k]} line`;
export const COLORS = { Red: "#ff0000", Maroon: "#800000", Green: "#008000", Olive: "#808000", Navy: "#000080", Purple: "#800080", Teal: "#008080", Gray: "#808080", Lime: "#00ff00", Yellow: "#ffff00", Blue: "#0000ff", Fuchsia: "#ff00ff", Aqua: "#00ffff" };
/** kind: [key, check box text, unsupported?] */
export const CONDS = {
  mail: [["from"], ["subject"], ["body"], ["to"], ["cc"], ["tocc"], ["priority", "Where the message is marked as priority"], ["account", "Where the message is from the specified account"], ["size", "Where the message size is more than size"], ["attach", "Where the message has an attachment"], ["secure", "Where the message is secure", 1], ["all", "For all messages"]],
  news: [["group", "Where the message is on specified newsgroup"], ["from"], ["subject"], ["account", "Where the message is from the specified account"], ["days", "Where the message was sent more than days ago"], ["lines", "Where the number of lines in the message is more than lines", 1], ["all", "For all messages"]] };
for (const l of Object.values(CONDS)) for (const c of l) c[1] ||= `${where(c[0])} contains ${noun[c[0]]}`;
export const ACTS = {
  mail: [["move", "Move it to the specified folder"], ["copy", "Copy it to the specified folder"], ["delete", "Delete it"], ["forward", "Forward it to people"], ["color", "Highlight it with color"], ["flag", "Flag it"], ["read", "Mark it as read"], ["watch", "Mark the message as watched or ignored"], ["reply", "Reply with message", 1], ["stop", "Stop processing more rules"], ["nodownload", "Do not Download it from the server", 1], ["delserver", "Delete it from server"]],
  news: [["delete", "Delete it"], ["color", "Highlight it with color"], ["flag", "Flag it"], ["read", "Mark it as read"], ["watch", "Mark the message as watched or ignored"], ["fordownload", "Mark it for download", 1], ["stop", "Stop processing more rules"]] };
const NEEDS = new Set(["from", "subject", "body", "to", "cc", "tocc", "priority", "account", "size", "days", "group", "move", "copy", "forward", "color", "watch"]);
export const complete = i => !NEEDS.has(i.k) || (Array.isArray(i.v) ? i.v.length > 0 : i.v != null && i.v !== "");

const folder = uri => { try { return MailServices.folderLookup.getFolderForURL(uri); } catch (e) { return null; } };
export const servers = t => MailServices.accounts.allServers.filter(s => t == "news" ? s.type == "nntp" : ["imap", "pop3", "ews", "graph"].includes(s.type) && s.canHaveFilters);
const roots = t => servers(t).map(s => s.rootFolder);
const places = t => t == "news" ? roots(t).flatMap(r => [r, ...r.subFolders]) : roots(t);

/** the text of a rule as runs: ["text"] or ["text", link id]; the link id names the value to edit */
export function describe(r) {
  const o = [[r.enabled ? "" : "This rule is currently turned off.\n"], ["Apply this rule after the message arrives\n"]], q = l => l.map(x => `'${x}'`);
  r.conds.forEach((c, i) => {
    if (i) o.push(["    "], [r.and ? "and" : "or", "andor"], [" "]); const id = "c:" + c.k, ok = complete(c);
    if (c.k in LISTS) o.push([where(c.k) + " "], [(c.not ? "does not contain " : "contains ") + (ok ? q(c.v).join(c.all ? " and " : " or ") : noun[c.k]), id]);
    else if (c.k == "priority") o.push(["Where the message is marked as "], [ok ? c.v + " priority" : "priority", id]);
    else if (c.k == "account") o.push(["Where the message is from the "], [ok ? folder(c.v)?.server.prettyName ?? c.v : "specified", id], [" account"]);
    else if (c.k == "group") o.push(["Where the message is on "], [ok ? folder(c.v)?.name ?? c.v : "specified", id], [" newsgroup"]);
    else if (c.k == "size") o.push(["Where the message size is more than "], [ok ? c.v + " KB" : "size", id]);
    else if (c.k == "days") o.push(["Where the message was sent more than "], [ok ? c.v + " days" : "days", id], [" ago"]);
    else if (c.k == "attach") o.push(["Where the message has an attachment"]); else if (c.k == "all") o.push(["For all messages"]); else o.push([c.text || c.k]);
    o.push(["\n"]);
  });
  r.acts.forEach((a, i) => {
    if (i) o.push(["    and "]); const id = "a:" + a.k, ok = complete(a);
    if (a.k == "move" || a.k == "copy") o.push([(a.k == "move" ? "Move" : "Copy") + " it to the "], [ok ? r.label?.(a.v) ?? folder(a.v)?.localizedName ?? a.v : "specified", id], [" folder"]);
    else if (a.k == "forward") o.push(["Forward it to "], [ok ? q(a.v).join("; ") : "people", id]); else if (a.k == "color") o.push(["Highlight it with "], [ok ? a.v : "color", id]);
    else if (a.k == "watch") o.push(["Mark the message as "], [ok ? a.v : "watched or ignored", id]);
    else o.push([{ delete: "Delete it", flag: "Flag it", read: "Mark it as read", stop: "Stop processing more rules", delserver: "Delete it from server" }[a.k] || a.text || a.k]);
    o.push(["\n"]);
  });
  if (r.foreign) o.push([`\nThis rule was made in Thunderbird's filter editor. Modify opens that editor.`]);
  return o.filter(x => x[0]);
}
const clean = r => JSON.stringify([r.name, r.enabled, r.and, r.conds, r.acts, !!r.foreign && r.sig]);

// ---- filter -> rule
const tagName = k => { const n = Object.keys(COLORS).find(c => "oe_" + c.toLowerCase() == k); return n || null; };
function parse(f, place, t) {
  const r = { name: f.filterName, enabled: f.enabled, and: true, conds: [], acts: [], at: [place.URI], raw: { [place.URI]: f } }, terms = f.searchTerms, bad = w => { r.foreign = true; r.sig = (r.sig || "") + w; };
  if (terms.length > 1) { r.and = terms[1].booleanAnd; if (terms.slice(1).some(x => x.booleanAnd != r.and)) bad("mixed"); }
  for (const x of terms) {
    if (x.matchAll) { r.conds.push({ k: "all" }); continue; } const v = x.value;
    if (x.attrib == A.Custom && x.customId == LISTTERM) { try { const c = JSON.parse(decodeURIComponent(v.str)); r.conds.push({ k: c.k, v: c.v, not: !!c.not, all: !!c.all }); } catch (e) { bad("list"); } continue; }
    const k = Object.keys(LISTS).find(n => LISTS[n] == x.attrib);
    if (k && [O.Contains, O.DoesntContain].includes(x.op)) { const not = x.op == O.DoesntContain, last = r.conds.at(-1); if (last?.k == k && last.not == not && !last.shut) { last.v.push(v.str); last.all = not ? !r.and : r.and; } else r.conds.push({ k, v: [v.str], not, all: false }); }
    else if (x.attrib == A.Priority && x.op == O.Is && [P.high, P.low].includes(v.priority)) r.conds.push({ k: "priority", v: v.priority == P.high ? "High" : "Low" });
    else if (x.attrib == A.Size && x.op == O.IsGreaterThan) r.conds.push({ k: "size", v: v.size }); else if (x.attrib == A.AgeInDays && x.op == O.IsGreaterThan) r.conds.push({ k: "days", v: v.age });
    else if (x.attrib == A.HasAttachmentStatus && x.op == O.Is) r.conds.push({ k: "attach" }); else { bad(`t${x.attrib}/${x.op}/${x.termAsString}`); r.conds.push({ k: "other", text: x.termAsString.replace(/,/g, " ") }); }
  }
  if (new Set(r.conds.map(c => c.k)).size != r.conds.length) bad("twice");
  for (const a of f.sortedActionList) {
    const y = a.type;
    if (y == T.MoveToFolder) r.acts.push({ k: "move", v: a.targetFolderUri }); else if (y == T.CopyToFolder) r.acts.push({ k: "copy", v: a.targetFolderUri });
    else if (y == T.Delete) r.acts.push({ k: "delete" }); else if (y == T.MarkFlagged) r.acts.push({ k: "flag" }); else if (y == T.MarkRead) r.acts.push({ k: "read" }); else if (y == T.StopExecution) r.acts.push({ k: "stop" }); else if (y == T.DeleteFromPop3Server) r.acts.push({ k: "delserver" });
    else if (y == T.Forward) { const l = r.acts.find(q => q.k == "forward"); l ? l.v.push(a.strValue) : r.acts.push({ k: "forward", v: [a.strValue] }); }
    else if (y == T.WatchThread || y == T.KillThread) r.acts.push({ k: "watch", v: y == T.WatchThread ? "watched" : "ignored" }); else if (y == T.AddTag && tagName(a.strValue)) r.acts.push({ k: "color", v: tagName(a.strValue) });
    else { bad(`a${y}`); r.acts.push({ k: "other", text: "(other action)" }); }
  }
  if (!(f.filterType & (FT.InboxRule | FT.NewsRule))) bad("type" + f.filterType);
  if (new Set(r.acts.map(c => c.k)).size != r.acts.length) bad("twice"); if (!r.acts.length) bad("none"); return r;
}
export function load(t) {
  const out = [], pl = places(t), all = roots(t).length;
  for (const p of pl) { let L; try { L = p.getEditableFilterList(null); } catch (e) { continue; } for (let i = 0; i < L.filterCount; i++) { const f = L.getFilterAt(i); if (f.temporary || f.filterName == BLOCK) continue; const r = parse(f, p, t), k = clean(r), had = out.find(x => x.key == k && !(p.URI in x.raw)); if (had) { had.at.push(p.URI); Object.assign(had.raw, r.raw); } else { r.key = k; out.push(r); } } }
  for (const r of out) { const root = r.at.filter(u => folder(u)?.isServer); if (root.length < all || !root.length) { const k = root.length ? "account" : "group"; r.at.length == 1 ? r.conds.unshift({ k, v: r.at[0] }) : (r.some = true); if (r.conds.length > 1 && r.conds.at(-1).k == "all") r.conds.pop(); } r.key = clean(r); }
  return out;
}
/** null when the rule can be written, else the reason in plain words */
export function problem(r) {
  if (r.foreign) return null; const c = r.conds.filter(x => !["account", "group", "all"].includes(x.k)); if (c.length < 2) return null;
  const b = c.find(x => x.k == "body" && x.v.length > 1 && inner(x) != r.and); return b ? "Several words for the message body can be combined with other conditions only if all criteria use the same choice (all or any).\n\nClick Options for the words of the message body, or click 'and' in the description, and choose the same for both." : null;
}
function ensureTag(name) { const key = "oe_" + name.toLowerCase(); let have = false; try { have = !!MailServices.tags.getTagForKey(key); } catch (e) {} if (!have) MailServices.tags.addTagForKey(key, name, COLORS[name], ""); return key; }
function build(L, r, t) {
  const f = L.createFilter(r.name), c = r.conds.filter(x => !["account", "group", "all"].includes(x.k)), one = c.length == 1 && c[0].k in LISTS, top = one ? inner(c[0]) : r.and;
  const term = (attrib, op, set, id) => { const x = f.createTerm(); x.attrib = attrib; x.op = op; x.booleanAnd = top; if (id) x.customId = id; const v = x.value; v.attrib = attrib; set(v); x.value = v; f.appendTerm(x); };
  if (!c.length) { const x = f.createTerm(); x.attrib = A.Subject; x.op = O.Contains; x.matchAll = true; x.booleanAnd = true; f.appendTerm(x); }
  for (const x of c) {
    if (x.k in LISTS) { if (x.v.length == 1 || one || inner(x) == r.and) for (const s of x.v) term(LISTS[x.k], x.not ? O.DoesntContain : O.Contains, v => { v.str = s; });
      else term(A.Custom, O.Contains, v => { v.str = encodeURIComponent(JSON.stringify({ k: x.k, v: x.v, not: x.not ? 1 : 0, all: x.all ? 1 : 0 })).replace(/[()'!*~]/g, h => "%" + h.charCodeAt(0).toString(16)); }, LISTTERM); }
    else if (x.k == "priority") term(A.Priority, O.Is, v => { v.priority = x.v == "High" ? P.high : P.low; }); else if (x.k == "size") term(A.Size, O.IsGreaterThan, v => { v.size = +x.v; });
    else if (x.k == "days") term(A.AgeInDays, O.IsGreaterThan, v => { v.age = +x.v; }); else if (x.k == "attach") term(A.HasAttachmentStatus, O.Is, v => { v.status = Ci.nsMsgMessageFlags.Attachment; });
  }
  const act = (type, set) => { const a = f.createAction(); a.type = type; set?.(a); f.appendAction(a); };
  for (const a of r.acts) switch (a.k) {
    case "move": act(T.MoveToFolder, x => { x.targetFolderUri = a.v; }); break; case "copy": act(T.CopyToFolder, x => { x.targetFolderUri = a.v; }); break;
    case "delete": act(T.Delete); break; case "flag": act(T.MarkFlagged); break; case "read": act(T.MarkRead); break; case "delserver": act(T.DeleteFromPop3Server); break;
    case "forward": for (const m of a.v) act(T.Forward, x => { x.strValue = m; }); break; case "color": act(T.AddTag, x => { x.strValue = ensureTag(a.v); }); break;
    case "watch": act(a.v == "watched" ? T.WatchThread : T.KillThread); break; case "stop": act(T.StopExecution);
  }
  f.filterType = (t == "news" ? FT.NewsRule : FT.InboxRule) | FT.Manual; f.enabled = r.enabled; return f;
}
const target = (r, t) => { const c = r.conds.find(x => x.k == "account" || x.k == "group"); return c ? [c.v] : r.some || r.foreign ? r.at : roots(t).map(f => f.URI); };
export function save(t, rules) {
  for (const p of places(t)) {
    let L; try { L = p.getEditableFilterList(null); } catch (e) { continue; }
    const keep = []; for (let i = L.filterCount - 1; i >= 0; i--) { const f = L.getFilterAt(i); if (f.temporary || f.filterName == BLOCK) { keep.unshift(f); continue; } }
    const next = []; for (const r of rules) if (target(r, t).includes(p.URI)) { let f = r.raw?.[p.URI]; if (!f || !r.foreign && r.key != clean(r)) f = build(L, r, t); f.enabled = r.enabled; next.push(f); }
    while (L.filterCount) L.removeFilterAt(0); [...keep, ...next].forEach((f, i) => L.insertFilterAt(i, f)); L.saveToDefaultFile();
  }
}
/** a temporary filter list for Apply Now */
export function tempList(place, rules, t) { const L = MailServices.filters.getTempFilterList(place); let n = 0; for (const r of rules) { const f = Object.values(r.raw || {})[0] && r.key == clean(r) ? Object.values(r.raw)[0] : build(L, r, t); if (!r.enabled) f.enabled = true; L.insertFilterAt(n++, f); } return L; }

// ---- blocked senders: one filter per account, kept in step with the list
const PREF = "paneless.oe.blockedSenders";
export const blocked = () => { try { return JSON.parse(Services.prefs.getStringPref(PREF, "[]")); } catch (e) { return []; } };
export function saveBlocked(list) { Services.prefs.setStringPref(PREF, JSON.stringify(list)); for (const t of ["mail", "news"]) for (const p of roots(t)) pushBlocked(p, t, list); }
function pushBlocked(p, t, list = blocked()) {
  let L; try { L = p.getEditableFilterList(null); } catch (e) { return; } const l = list.filter(b => b[t]); let had = false; for (let i = L.filterCount - 1; i >= 0; i--) if (L.getFilterAt(i).filterName == BLOCK) { L.removeFilterAt(i); had = true; } if (!l.length) { if (had) L.saveToDefaultFile(); return; }
  const f = build(L, { name: BLOCK, enabled: true, and: false, conds: [{ k: "from", v: l.map(b => b.a.includes("@") ? b.a : "@" + b.a), all: false }], acts: [{ k: "delete" }, { k: "stop" }] }, t); L.insertFilterAt(0, f); L.saveToDefaultFile();
}
export function isBlocked(author) { const a = (MailServices.headerParser.parseEncodedHeader(author)[0]?.email || author).toLowerCase(); return blocked().some(b => a.includes(b.a.includes("@") ? b.a.toLowerCase() : "@" + b.a.toLowerCase())); }
/** rules that apply to all accounts also apply to a new one, as in Outlook Express */
export function adopt(server) {
  const t = server.type == "nntp" ? "news" : "mail", p = server.rootFolder, n = roots(t).length; if (n < 1 || !roots(t).some(f => f.URI == p.URI)) return; pushBlocked(p, t);
  const others = roots(t).filter(f => f.URI != p.URI); if (!others.length) return; const L = p.getEditableFilterList(null); if ([...Array(L.filterCount).keys()].some(i => L.getFilterAt(i).filterName != BLOCK)) return;
  let k = 0; for (const r of load(t)) if (!r.foreign && others.every(o => o.URI in r.raw)) { const c = { ...r, conds: r.conds.filter(x => x.k != "account") }; if (!c.conds.length) c.conds = [{ k: "all" }]; L.insertFilterAt(L.filterCount, build(L, c, t)); k++; } if (k) L.saveToDefaultFile();
}
/** search term for "any of these words" inside a rule whose criteria are joined with "and" (or the reverse): Thunderbird's filter files have no brackets */
export function registerTerm() {
  if (MailServices.filters.getCustomTerm?.(LISTTERM)) return;
  MailServices.filters.addCustomTerm({ QueryInterface: ChromeUtils.generateQI(["nsIMsgSearchCustomTerm"]), id: LISTTERM, name: "Outlook Express word list", needsBody: false, getEnabled: () => false, getAvailable: () => false, getAvailableOperators: () => [O.Contains],
    match(h, value) { let c; try { c = JSON.parse(decodeURIComponent(value)); } catch (e) { return false; } const s = { from: () => h.mime2DecodedAuthor, subject: () => h.mime2DecodedSubject, to: () => h.mime2DecodedRecipients, cc: () => h.ccList, tocc: () => h.mime2DecodedRecipients + "\n" + h.ccList }[c.k]?.().toLowerCase() ?? ""; const hit = w => s.includes(w.toLowerCase()); return (c.all ? c.v.every(hit) : c.v.some(hit)) != !!c.not; } });
}
