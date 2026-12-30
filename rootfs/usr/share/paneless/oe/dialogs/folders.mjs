// Folder dialogs: Move/Copy/Go to Folder, Create Folder, folder Properties, Show/Hide IMAP Folders, Newsgroup Subscriptions, message Properties.
const { sourceAfter, showAfter } = ChromeUtils.importESModule("chrome://paneless-oe/content/dialogs/open.sys.mjs");
import { OE, MailServices, Page, Sheet, TabBox, TreeView, ListView, X, Y, el, px, icon, size, title, msg, ask, child, dialog, ui, cap, close, setText, prefs, guard, arg, strip, winPath, focusFirst } from "chrome://paneless-oe/content/dialogs/engine.mjs";
import { ico } from "chrome://paneless-oe/content/dialogs/accounts.mjs";
const F = Ci.nsMsgFolderFlags, AC = MailServices.accounts, own = () => arg.owner || Services.wm.getMostRecentWindow("mail:3pane");
const SPECIAL = [[F.Inbox, 7, "inbox"], [F.Queue, 8, "queue"], [F.SentMail, 9, "sent"], [F.Trash, 10, "trash"], [F.Drafts, 11, "drafts"]];
export const special = f => SPECIAL.findIndex(s => f.getFlag(s[0]));
export function folderName(f) { if (f.isServer) return f.server.prettyName; const s = SPECIAL[special(f)], n = f.localizedName || f.name; return s && f.parent?.isServer && /^(inbox|outbox|unsent messages|sent|sent items|trash|deleted items|drafts)$/i.test(n) ? OE.folderNames[s[2]] : n; }
export function folderIcon(f, sz = 16) { const s = f.isServer ? { none: 20, nntp: 16 }[f.server.type] ?? 19 : f.server.type == "nntp" ? 15 : SPECIAL[special(f)]?.[1] ?? 6; return strip("fld" + sz, s, sz); }
const order = (a, b) => { const x = special(a), y = special(b); return (x < 0 ? 99 : x) - (y < 0 ? 99 : y) || folderName(a).localeCompare(folderName(b)); };
const servers = () => [...AC.accounts.map(a => a.incomingServer).filter(s => s && s.type != "im"), ...(AC.accounts.some(a => a.incomingServer?.type == "none") ? [] : [AC.localFoldersServer])].filter((s, i, l) => l.indexOf(s) == i).sort((a, b) => (a.type == "none" ? -1 : 0) - (b.type == "none" ? -1 : 0));
/** fills a tree with "Outlook Express" > accounts > folders; o.can(folder) false = the branch is left out */
export function folderTree(tree, o = {}) {
  let hit = null; const node = f => { const n = { label: folderName(f), icon: folderIcon(f), data: f, children: [...f.subFolders].filter(x => !x.getFlag(F.Virtual) || o.virtual).sort(order).map(node), open: f.isServer }; if (o.folder && f.URI == o.folder.URI) hit = n; return n; };
  const root = { label: "Outlook Express", icon: strip("fld16", 21), open: true, children: servers().filter(s => !o.server || o.server(s)).map(s => node(s.rootFolder)) };
  tree.items = [root]; tree.select(hit || root); return root;
}
export function choose(a) {
  title(a.title || "Outlook Express"); const p = dialog("o134", { title: a.title || "Outlook Express", ok: () => { const f = t.cur?.data; if (!f ? !a.root : !a.any && !(f.canFileMessages || /folder/i.test(a.text || "") && f.canCreateSubfolders)) { msg("Please select a folder."); return false; } a.result = f || null; } });
  if (a.text) p.text(1002, a.text, true); const t = p.c[1001].tree, news = a.any || /go to/i.test(a.title || ""), srv = s => (news || s.type != "nntp") && s.type != "rss" || a.any;
  folderTree(t, { folder: a.folder, server: srv, virtual: news }); t.ondbl = n => { if (n.data && !n.data.isServer) p.c[1].el.click(); };
  p.on(1003, () => { const at = t.cur?.data || AC.localFoldersServer.rootFolder, r = child("folders-named", { parent: at }).result; if (r) setTimeout(() => { const f = at.containsChildNamed(r) ? at.getChildNamed(r) : at; folderTree(t, { folder: f, server: srv }); }, at.server.type == "imap" ? 1200 : 50); });
  focusFirst(t.el);
}
/** checks a name as the original does; creates through Thunderbird (it talks to the server itself) */
function make(parent, name) {
  const n = name.trim(); if (!n) { msg("A folder name must contain at least one character."); return false; }
  if (!parent.canCreateSubfolders) { msg("The folder could not be created."); return false; }
  if (parent.containsChildNamed(n)) { msg("A folder with that name already exists. Please use another name."); return false; }
  const d = parent.server.type == "imap" ? parent.server.QueryInterface(Ci.nsIImapIncomingServer) : null; if (d && parent.hierarchyDelimiter && n.includes(parent.hierarchyDelimiter)) { msg(`The '${parent.hierarchyDelimiter}' character is reserved on this IMAP server. Please choose another folder name.`); return false; }
  try { parent.createSubfolder(n, own()?.msgWindow || null); return true; } catch (e) { OE.log("create folder: " + e); msg("The folder could not be created."); return false; }
}
export function named(a) { const p = dialog("o45", { ok: () => { if (!make(a.parent, p.get(101))) return false; a.result = p.get(101).trim(); } }); focusFirst(p.c[101].el); }
export function create(a) {
  const p = dialog("o133", { ok: () => { const f = t.cur?.data || AC.localFoldersServer.rootFolder; if (!make(f, p.get(1000))) { p.focus(1000); return false; } a.result = p.get(1000).trim(); } });
  const t = p.c[1001].tree; folderTree(t, { folder: a.folder, server: s => !["nntp", "rss"].includes(s.type) }); focusFirst(p.c[1000].el);
}

// ---------------------------------------------------------------------------------------------- folder Properties
const KB = n => Math.ceil(Math.max(0, n) / 1024).toLocaleString("en-US") + "KB";
export async function props(a) {
  const f = a.folder, news = f.server.type == "nntp", net = news || f.server.type == "imap"; let file = ""; try { file = f.filePath.path; } catch (e) {}
  if (f.isServer) { close(); OE.run("tools.accounts", own(), { tab: news ? 2 : 1 }); return; }
  const gen = { name: "General", key: news ? "o116" : "o115", art: { 1005: folderIcon(f, 32) },
    init(p) { news ? p.text(1002, folderName(f), true) : p.set(1001, folderName(f)); const t = f.getTotalMessages(false), u = Math.max(0, f.getNumUnread(false)); let nd = 0; if (net && t >= 0) try { for (const h of f.msgDatabase.enumerateMessages()) if (!(h.flags & Ci.nsMsgMessageFlags.Offline)) nd++; } catch (e) {} p.text(1003, net ? `${Math.max(0, t)} message(s), ${u} unread, ${nd} not downloaded` : `${Math.max(0, t)} message(s), ${u} unread`, true).set(1006, winPath(file)); } };
  const sync = { name: "Synchronize", key: news ? "o143" : "o151", art: { [-1]: "" },
    init(p) { icon(p.anon.find(c => c.el.classList.contains("ic")).el, strip("opt32", news ? 4 : 1, 32)); const all = f.getFlag(F.Offline), chk = f.getFlag(F.CheckNew); p.set(1001, all || chk).set(1004, all).set(1002, !all); p.enable(1003, false); const up = () => { p.enable([1002, 1004], p.get(1001)); }; p.on(1001, up); up(); if (news) p.enable(1002, false), all || p.set(1004, true); },
    apply(p) { const on = p.get(1001), all = on && p.get(1004); all ? f.setFlag(F.Offline) : f.clearFlag(F.Offline); if (!news) on ? f.setFlag(F.CheckNew) : f.clearFlag(F.CheckNew); } };
  const local = { name: "Local File", key: "o121", art: { 1005: strip("opt32", 20, 32) },
    init(p) {
      const show = () => { p.text(2053, KB(f.sizeOnDisk), true).text(2054, KB(f.expungedBytes), true); }; show(); const fp = own()?.document.getElementById("tabmail")?.currentAbout3Pane?.folderPane, busy = on => document.documentElement.toggleAttribute("busy", on);
      const compact = () => new Promise(r => { busy(true); const end = () => { busy(false); show(); r(); }; try { f.compact({ OnStartRunningUrl() {}, OnStopRunningUrl: end }, own().msgWindow); setTimeout(end, 20000); } catch (e) { end(); } }); p.on(2059, compact);
      p.on(2055, async () => { if (!ask("This removes the downloaded message bodies from this computer. The messages stay on the server.\n\nDo you want to continue?", { def: 1 })) return; const db = f.msgDatabase; for (const h of db.enumerateMessages()) if (h.flags & Ci.nsMsgMessageFlags.Offline) db.markOffline(h.messageKey, false, null); await compact(); });
      const reset = q => async () => { if (!ask(q, { def: 1 })) return; busy(true); try { await fp.rebuildFolderSummary(f); } catch (e) { OE.log("reset " + e); } busy(false); show(); };
      p.on(2060, reset("This deletes the headers and message bodies kept on this computer. The messages stay on the server and are listed again when you open the folder.\n\nDo you want to continue?")); p.on(2121, reset("This deletes the headers and message bodies kept on this computer and downloads the headers again.\n\nDo you want to continue?")); if (!fp) p.enable([2060, 2121], false);
      for (const i of [2059, 2055, 2060, 2121]) p.c[i].el.dataset.nodirty = "1";
    } };
  cap.help = true; const sh = new Sheet({ title: folderName(f) + " Properties", w: 227, h: 215, pages: net ? [gen, sync, local] : [gen] });
  const b = px(el("button", "abs", document.body, { type: "button" }), 6, sh.H - 30, 75, 23); setText(el("span", "", b), "Ad&vanced..."); b.dataset.help = "Opens the folder settings that Outlook Express 5 did not have: repair, retention, sharing and quota.";
  b.addEventListener("click", () => { const w = own(); close(); w.document.getElementById("tabmail")?.currentAbout3Pane?.folderPane.editFolder(null, f); }); await sh.open(0);
}

// ---------------------------------------------------------------------------------------------- Show/Hide IMAP Folders, Newsgroup Subscriptions
const MAXROWS = 1500;
/** tab control with the tabs along its lower edge (TCS_BOTTOM) */
function bottomTabs(parent, x, y, w, h, names) {
  px(el("div", "btb", parent), x, y, w, h - 21); const s = px(el("div", "bts", parent), x, y + h - 23, w, 22), o = { cur: 0, onselect: null, step(d) { o.select((o.cur + d + names.length) % names.length); }, select(i) { o.cur = i; [...s.children].forEach((e, k) => e.classList.toggle("sel", k == i)); o.onselect?.(i); } };
  names.forEach((n, i) => { const e = el("div", "bt", s); e.textContent = n; e.addEventListener("mousedown", () => o.select(i)); }); s.children[0].classList.add("sel"); return { strip: o };
}
export function imap(a) { return lists(a, false); }
export function newsgroups(a) { return lists(a, true); }
function lists(a, news) {
  cap.help = true; const TABS = news ? ["All", "Subscribed", "New"] : ["All", "Visible"], p = new Page(document.body, news ? "o12" : "o14", { hide: [2001, 1016], lists: { 2005: { header: false, cls: "big" }, 2001: { header: false } } }); size(p.w, p.h); title(news ? "Newsgroup Subscriptions" : "Show/Hide IMAP Folders");
  const SV = servers().filter(s => s.type == (news ? "nntp" : "imap")), st = new Map(); let cur = null, tab = 0, t = p.c[1016];
  const tb = bottomTabs(p.el, t.x, t.y, t.w, t.h, TABS), L = new ListView(p.el, { multi: true, full: false, cols: news ? [{ t: "Newsgroup", w: 250 }, { t: "Description", w: 140 }] : [{ t: "Folder", w: 380 }] }); const z = p.c[2001]; px(L.el, z.x, z.y, z.w, z.h); L.el.style.zIndex = 5;
  const [bs, bh] = [1014, 1015], find = 2002, S = () => st.get(cur), on = r => S().set.has(r.path) != S().chg.has(r.path);
  const draw = () => {
    const s = S(); if (!s?.done) { L.items = []; return; } const q = p.get(find).trim().toLowerCase().split(/\s+/).filter(Boolean), l = s.all.filter(r => (tab == 1 ? on(r) : tab == 2 ? s.fresh?.has(r.path) : true) && q.every(w => r.name.toLowerCase().includes(w)));
    L.items = l.slice(0, MAXROWS).map(r => ({ cells: [r.name, ""], icon: on(r) ? strip("fld16", news ? 15 : 6) : "", data: r })); if (l.length > MAXROWS) L.items = [...L.items, { cells: [`(${(l.length - MAXROWS).toLocaleString("en-US")} more. Type a part of the name above to find them.)`], gray: true }]; upd();
  };
  const upd = () => { const l = L.selected.filter(r => r.data); p.enable(bs, l.some(r => !on(r.data))); p.enable(bh, l.some(r => on(r.data))); p.enable(1020, l.length == 1); };
  L.onselect = upd; tb.strip.onselect = i => { tab = i; if (i == 2 && S() && !S().fresh) load(cur, true, true); else draw(); };
  const load = (s, force, fresh) => {
    const o = st.get(s) || { chg: new Set() }; st.set(s, o); o.done = false; draw(); const w = child2(s); const q = s.QueryInterface(Ci.nsISubscribableServer);
    const read = () => { const out = [], set = new Set(), walk = u => { for (const c of q.getChildURIs(u)) { if (q.isSubscribable(c)) { out.push({ path: c, name: c }); if (q.isSubscribed(c)) set.add(c); } if (q.hasChildren(c)) walk(c); } }; walk(null); return [out.sort((x, y) => x.name.localeCompare(y.name)), set]; };
    const done = () => { w.done(); const [l, set] = read(); q.subscribeListener = null; if (fresh) { o.fresh = new Set(l.map(r => r.path)); if (!l.length) msg("There are no new newsgroups available.", { icon: "info" }); } else { o.all = l; o.set = set; } o.done = true; o.q = q; if (cur == s) { p.enable([2007, find], true); draw(); } };
    q.subscribeListener = { QueryInterface: ChromeUtils.generateQI(["nsISubscribeListener"]), OnDonePopulating: () => setTimeout(done, 0) }; p.enable([2007, find], false);
    try { q.startPopulating(own().msgWindow, !!force, !!fresh); } catch (e) { OE.log("subscribe list: " + e); w.done(); q.subscribeListener = null; p.enable([2007, find], true); msg(e.result == 0x80550014 ? "Outlook Express is working offline. Clear Work Offline on the File menu, then try again." : "The list could not be downloaded from the server."); }
    w.stop = () => { try { q.stopPopulating(own().msgWindow); } catch (e) {} };
  };
  const child2 = s => { const w = { done() { m.remove(); }, stop: null }; const m = px(el("div", "wait", L.el), 60, 60, 270, 60); el("div", "", m).textContent = news ? "Downloading newsgroups..." : "Downloading list of folders..."; return w; };
  const flip = want => { const s = S(); for (const r of L.selected) if (r.data && on(r.data) != want) { s.chg.has(r.data.path) ? s.chg.delete(r.data.path) : s.chg.add(r.data.path); } const keep = L.selected.map(r => r.data?.path), top = L.body.scrollTop; draw(); for (const r of L.items) if (keep.includes(r.data?.path)) L.sel.add(r); L.mark(); L.body.scrollTop = top; };
  p.on(bs, () => flip(true)); p.on(bh, () => { if (ask(news ? "Are you sure that you want to unsubscribe from the selected newsgroups?" : "Are you sure that you want to hide the selected folders?")) flip(false); }); L.ondbl = r => { if (r?.data) flip(!on(r.data)); };
  p.on(2007, () => { p.set(find, ""); load(cur, true, false); }); p.c[find].input.addEventListener("input", draw);
  if (news) p.enable(2004, false);          // Thunderbird does not download newsgroup descriptions
  const save = () => { for (const [s, o] of st) { if (!o.chg.size || !o.q) continue; for (const c of o.chg) { try { o.set.has(c) ? o.q.unsubscribe(c) : o.q.subscribe(c); } catch (e) { OE.log("subscribe " + c + ": " + e); } } o.q.commitSubscribeChanges(); } clean(); };
  const clean = () => { for (const o of st.values()) try { o.q?.subscribeCleanup(); } catch (e) {} };
  p.on(1, () => { save(); close(); }); p.on(2, () => { clean(); close(); }); p.on(1020, () => { const r = L.current.data, s = cur; if (!on(r)) flip(true); save(); const w = own(); close(); showAfter(w, s, r.path); });
  const A = p.c[2005].list; A.items = SV.map(s => ({ cells: [s.prettyName], icon: ico(news ? "acct-101" : "acct-100", 32), data: s })); A.onselect = r => { if (r && r.data != cur) { cur = r.data; st.get(cur)?.done ? draw() : load(cur); } };
  if (!SV.length) { msg(news ? "No other newsgroup accounts could be found." : "No other e-mail accounts could be found."); close(); return; } A.select(A.items.find(r => a.server && r.data.key == a.server.key) || A.items[0]); ui.tab = d => tb.strip.step(d); focusFirst(p.c[find].el);
}

// ---------------------------------------------------------------------------------------------- message Properties
export async function message(a) {
  const h = a.hdr, f = h.folder, uri = f ? f.getUriForMsg(h) : a.uri; let raw = null; const D = us => new Date(us / 1000).toLocaleString("en-US", { weekday: "long", month: "long", day: "2-digit", year: "numeric", hour: "numeric", minute: "2-digit" }).replace(" at ", " ");
  const head = () => new Promise(res => { let t = ""; const sv = MailServices.messageServiceFromURI(uri), L = { QueryInterface: ChromeUtils.generateQI(["nsIStreamListener"]), onStartRequest() {}, onDataAvailable(r, s, o, n) { const i = Cc["@mozilla.org/scriptableinputstream;1"].createInstance(Ci.nsIScriptableInputStream); i.init(s); const b = i.readBytes(n); if (t.length < 400000) t += b; }, onStopRequest() { res(t.split(/\r?\n\r?\n/)[0]); } }; try { sv.streamMessage(uri, L, null, null, false, ""); } catch (e) { OE.log("headers: " + e); res(""); } });
  const text = head(), s = h.mime2DecodedSubject || "(No subject)", get = n => new RegExp(`^${n}:\\s*((?:.|\\r?\\n[ \\t])*)`, "im").exec(raw || "")?.[1].replace(/\r?\n[ \t]/g, " ").trim();
  const gen = { name: "General", key: "o58", art: { 171: strip("opt32", 1, 32) }, async init(p) {
    p.text(172, s, true).text(173, "From: " + h.mime2DecodedAuthor, true).text(178, f?.server.type == "nntp" ? "News Message" : "Mail Message", true).text(179, f ? folderName(f) : "", true).text(175, h.messageSize < 1048576 ? (h.messageSize / 1024).toFixed(2) + "KB" : (h.messageSize / 1048576).toFixed(2) + "MB", true).text(183, h.priority > Ci.nsMsgPriority.normal ? "High" : h.priority && h.priority < Ci.nsMsgPriority.normal && h.priority > Ci.nsMsgPriority.none ? "Low" : "Normal", true).text(185, D(h.date), true).text(187, h.getUint32Property("dateReceived") ? D(h.getUint32Property("dateReceived") * 1e6) : "", true).text(181, h.flags & Ci.nsMsgMessageFlags.Attachment ? "Yes" : "0", true);
    icon(p.c[171].el, strip("opt32", 5, 32)); const { MsgHdrToMimeMessage } = ChromeUtils.importESModule("resource:///modules/gloda/MimeMessage.sys.mjs"); if (f) try { MsgHdrToMimeMessage(h, null, (x, m) => { if (m && !window.closed) p.text(181, String(m.allUserAttachments.length), true); }, true, { partsOnDemand: true, examineEncryptedParts: true }); } catch (e) {}
  } };
  const det = { name: "Details", key: "o60", async init(p) { p.enable(170, false); p.set(136, "").on(137, () => { const w = own(); close(); sourceAfter(w, uri); }); text.then(t => { raw = t; const d = new TextDecoder("utf-8"); if (!window.closed) p.set(136, d.decode(Uint8Array.from(t, c => c.charCodeAt(0))).replace(/\r\n/g, "\n")); }); } };
  cap.help = true; const sh = new Sheet({ title: s, w: 227, h: 215, pages: [gen, det], apply: false }); await sh.open(a.page || 0);
}
