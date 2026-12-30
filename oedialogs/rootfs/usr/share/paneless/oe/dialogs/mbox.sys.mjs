// Messages from and to files: mail folder files (mbox: Netscape, Eudora, Thunderbird, Apple Mail, Google Takeout) and saved messages (*.eml).
// Files are only read when importing, and never overwritten when exporting. Messages enter Outlook Express through Thunderbird's own store.
import { MailServices } from "resource:///modules/MailServices.sys.mjs";
import { MailStringUtils } from "resource:///modules/MailStringUtils.sys.mjs";
import { setTimeout, clearTimeout } from "resource://gre/modules/Timer.sys.mjs";
const F = Ci.nsMsgFolderFlags, M = Ci.nsMsgMessageFlags, CHUNK = 4 << 20, MAX = 20000;
const LocalFile = Components.Constructor("@mozilla.org/file/local;1", "nsIFile", "initWithPath");
export const file = p => new LocalFile(p);
const bytes = async (path, offset, maxBytes) => MailStringUtils.uint8ArrayToByteString(await IOUtils.read(path, { offset, maxBytes }));

/* ---------------------------------------------------------------- finding folders */
const SKIP = /\.(msf|snm|toc|idx|dat|sqlite|json|js|ini|html?|lock|log|db|wab|txt|ics|vcf|csv|zip)$/i, EML = /\.eml$/i;
/** the mail folders below a file or directory: [{ name, path: [names], files, eml, size }], in order */
export async function scan(at) {
  const out = [], own = Services.dirsvc.get("ProfD", Ci.nsIFile); let seen = 0; const info = { dbx: 0 };
  const isMbox = async f => { try { return f.fileSize > 5 && (await bytes(f.path, 0, 5)) == "From "; } catch (e) { return false; } };
  const visit = async (dir, path, depth) => {
    if (depth > 12 || dir.equals(own)) return;
    const l = []; try { const e = dir.directoryEntries; while (e.hasMoreElements() && seen < MAX) { l.push(e.nextFile); seen++; } } catch (e) { return; }
    l.sort((a, b) => a.leafName.localeCompare(b.leafName)); const eml = [], dirs = [];
    for (const f of l) {
      if (f.leafName.startsWith(".") || f.isSymlink()) continue;
      if (f.isDirectory()) { dirs.push(f); continue; }
      if (/\.dbx$/i.test(f.leafName)) { info.dbx++; continue; }
      if (EML.test(f.leafName)) eml.push(f); else if (!SKIP.test(f.leafName) && await isMbox(f)) { const n = f.leafName.replace(/\.(mbox|mbx)$/i, ""); out.push({ path: [...path, n], files: [f.path], size: f.fileSize }); }
    }
    if (eml.length) out.push({ path: path.length ? path : [dir.leafName], files: eml.map(f => f.path), eml: true, size: eml.length });
    for (const d of dirs) {
      const n = d.leafName.replace(/\.(sbd|mbox)$/i, "");
      if (n == "cur" || n == "new" || n == "tmp") { if (n != "tmp") { const m = []; try { const e = d.directoryEntries; while (e.hasMoreElements() && seen < MAX) { const f = e.nextFile; seen++; if (f.isFile() && !f.isSymlink()) m.push(f.path); } } catch (e) {} if (m.length) out.push({ path: path.length ? path : [dir.leafName], files: m.sort(), eml: true, size: m.length }); } }
      else await visit(d, n == "Local Folders" ? path : [...path, n], depth + 1);
    }
  };
  if (!at.exists()) return { folders: [], ...info };
  if (at.isFile()) { if (EML.test(at.leafName)) out.push({ path: [at.parent.leafName], files: [at.path], eml: true, size: 1 }); else if (await isMbox(at)) out.push({ path: [at.leafName.replace(/\.(mbox|mbx)$/i, "")], files: [at.path], size: at.fileSize }); }
  else {
    const sub = n => { const f = at.clone(); f.append(n); return f; };
    if (sub("prefs.js").exists() && sub("Mail").exists()) { for (const n of ["Mail", "ImapMail"]) if (sub(n).exists()) await visit(sub(n), [], 1); } else await visit(at, [], 0);
  }
  return { folders: out, ...info };
}

/* ---------------------------------------------------------------- reading mbox */
// a separator: "From " at the start of a line, with a time of day, and a header (or nothing) on the next line
const SEP = /(^|\n)From [^\n]*\d{1,2}:\d{2}[^\n]*\n(?=[!-9;-~]+:|>?From |\r?\n|$)/g;
/** calls add(text) for every message of an mbox file; the file is read in pieces, so its size does not matter */
export async function readMbox(path, add, stop) {
  const size = (await IOUtils.stat(path)).size; let buf = "", pos = 0, first = true;
  while (true) {
    const part = pos < size ? await bytes(path, pos, CHUNK) : ""; pos += part.length; const end = !part.length || pos >= size; buf = buf ? buf + part : part;
    if (first && buf) { buf = buf.slice(buf.indexOf("\n") + 1); first = false; }                        // the first line is always a separator
    let from = 0; SEP.lastIndex = 0;
    for (let m; (m = SEP.exec(buf));) {
      if (!end && m.index + m[0].length > buf.length - 2) break;                                         // the next line is not there yet
      if (m.index >= from) await add(buf.slice(from, m.index + m[1].length)); from = m.index + m[0].length; SEP.lastIndex = from - 1; if (stop?.()) return;
    }
    buf = buf.slice(from); if (end) { if (buf.trim()) await add(buf); return; }
  }
}
/** one message as it is handed to Thunderbird: { text, flags, keys } or null for a deleted one */
export function clean(raw, mbox) {
  let t = raw.replace(/\r\n/g, "\n"); if (!mbox) t = t.replace(/^From [^\n]*\n/, ""); else t = t.replace(/^>(>*From )/gm, "$1").replace(/\n\n$/, "\n");
  const e = t.indexOf("\n\n"), head = e < 0 ? t : t.slice(0, e + 1), body = e < 0 ? "\n" : t.slice(e + 1); let flags = 0, keys = "", known = false;
  const h = head.replace(/^(X-Mozilla-Status|X-Mozilla-Status2|X-Mozilla-Keys|Status|X-Status):[ \t]*([^\n]*)\n/gim, (x, n, v) => {
    n = n.toLowerCase(); if (n == "x-mozilla-status") { flags = parseInt(v, 16) & 0xffff || 0; known = true; } else if (n == "x-mozilla-keys") keys = v.trim(); else if (n == "status" && !known && /R/.test(v)) flags |= M.Read; else if (n == "x-status" && !known) flags |= (/A/.test(v) ? M.Replied : 0) | (/F/.test(v) ? M.Marked : 0); return "";
  });
  return flags & M.Expunged ? null : { text: h + body, flags: flags & (M.Read | M.Replied | M.Marked | M.Forwarded), keys };
}

/* ---------------------------------------------------------------- importing */
const NAMES = [[/^(inbox|in)$/i, F.Inbox], [/^(sent|sent items|sent mail|out)$/i, F.SentMail], [/^(trash|deleted items|deleted messages)$/i, F.Trash], [/^drafts$/i, F.Drafts]];
/** the folder below Local Folders with this path; made when it is not there. Nothing may land in the Outbox: it would be sent. */
export function target(path) {
  let f = MailServices.accounts.localFoldersServer.rootFolder; path = path.map(n => n.replace(/[\x00-\x1f\/\\]/g, "-").trim() || "Folder").map(n => (/^(outbox|unsent messages|queue)$/i.test(n) ? n + " (imported)" : n));
  path.forEach((n, i) => {
    const s = i == 0 && NAMES.find(x => x[0].test(n)), hit = s && f.getFolderWithFlags(s[1]);
    if (hit) { f = hit; return; }
    if (!f.containsChildNamed(n)) f.QueryInterface(Ci.nsIMsgLocalMailFolder).createLocalSubfolder(n); f = f.getChildNamed(n);
  });
  return f;
}
/** o.progress(folder name, n, of), o.stop(). Returns { count, bad: [folder names] } */
export async function importAll(list, o) {
  const res = { count: 0, bad: [] };
  for (const [i, s] of list.entries()) {
    if (o.stop()) break; const name = s.path.at(-1); let bad = false, n = 0, t = null, wait = [];
    const flush = () => {
      if (!wait.length) return; const w = wait; wait = [];
      for (const m of w) { try { const h = t.addMessage(m.text); if (!h) throw new Error("no header"); if (m.flags & M.Read) h.markRead(true); if (m.flags & M.Marked) h.markFlagged(true); if (m.flags & (M.Replied | M.Forwarded)) h.orFlags(m.flags & (M.Replied | M.Forwarded)); if (m.keys) h.setStringProperty("keywords", m.keys); res.count++; } catch (e) { bad = true; console.error("import: " + name, e); } }
    };
    try {
      const f = target(s.path); t = f.QueryInterface(Ci.nsIMsgLocalMailFolder);
      const add = async raw => { const m = clean(raw, !s.eml); n++; if (m && m.text.trim()) wait.push(m); if (wait.length >= 20) { flush(); o.progress(name, n, s.eml ? s.files.length : 0, i, list.length); await new Promise(r => setTimeout(r, 0)); } };
      o.progress(name, 0, s.eml ? s.files.length : 0, i, list.length); await new Promise(r => setTimeout(r, 0));
      for (const p of s.files) { if (o.stop()) break; if (s.eml) await add(await bytes(p)); else await readMbox(p, add, o.stop); }
      flush(); f.clearNewMessages(); f.hasNewMessages = false; f.biffState = Ci.nsIMsgFolder.nsMsgBiffState_NoMail; f.updateSummaryTotals(true);
    } catch (e) { bad = true; console.error("import: " + name, e); }
    if (bad) res.bad.push(name);
  }
  return res;
}

/* ---------------------------------------------------------------- exporting */
export const exportable = f => !f.getFlag(F.Virtual) && !f.isServer && !f.noSelect;
/** the list of messages on an IMAP server may be older than the server: ask it first */
const refresh = f => new Promise((ok, no) => {
  if (f.server.type != "imap") return ok(); const t = setTimeout(() => no(new Error("no answer from the server")), 60000);
  f.QueryInterface(Ci.nsIMsgImapMailFolder).updateFolderWithListener(null, { QueryInterface: ChromeUtils.generateQI(["nsIUrlListener"]), OnStartRunningUrl() {}, OnStopRunningUrl(u, s) { clearTimeout(t); Components.isSuccessCode(s) ? ok() : no(new Error("the server could not be read")); } });
});
/** the whole message, exactly as it is stored */
export const source = (f, h) => new Promise((ok, no) => {
  const parts = [], bin = Cc["@mozilla.org/binaryinputstream;1"].createInstance(Ci.nsIBinaryInputStream), uri = f.getUriForMsg(h), t = setTimeout(() => no(new Error("no answer")), 120000);
  MailServices.messageServiceFromURI(uri).streamMessage(uri, { QueryInterface: ChromeUtils.generateQI(["nsIStreamListener", "nsIRequestObserver"]), onStartRequest() {}, onDataAvailable(r, s, off, n) { bin.setInputStream(s); parts.push(bin.readBytes(n)); }, onStopRequest(r, st) { clearTimeout(t); Components.isSuccessCode(st) && parts.length ? ok(parts.join("")) : no(new Error("the message could not be read")); } }, null, null, false, "");
});
const safe = n => n.replace(/[\x00-\x1f\/\\:*?"<>|]/g, "-").replace(/^\.+/, "").trim() || "Folder", DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"], MON = "JanFebMarAprMayJunJulAugSepOctNovDec";
const stamp = us => { const d = new Date(us / 1000), z = n => String(n).padStart(2, "0"); return `${DAYS[d.getUTCDay()]} ${MON.substr(d.getUTCMonth() * 3, 3)} ${z(d.getUTCDate())} ${z(d.getUTCHours())}:${z(d.getUTCMinutes())}:${z(d.getUTCSeconds())} ${d.getUTCFullYear()}`; };
/** one mbox file per folder, in a new directory below dir. Returns { count, bad, dir } */
export async function exportAll(folders, dir, o) {
  const day = new Date(), top = dir.clone(); top.append(`Outlook Express Export ${day.getFullYear()}-${String(day.getMonth() + 1).padStart(2, "0")}-${String(day.getDate()).padStart(2, "0")}`); top.createUnique(Ci.nsIFile.DIRECTORY_TYPE, 0o700);
  const res = { count: 0, bad: [], dir: top };
  for (const [i, f] of folders.entries()) {
    if (o.stop()) break; const name = o.name(f); let bad = false, out = null;
    try {
      o.progress(name, 0, 0, i, folders.length); try { await refresh(f); } catch (e) { bad = true; console.error("export: " + name, e); }
      const path = []; for (let p = f; !p.isServer; p = p.parent) path.unshift(safe(o.name(p))); const at = top.clone(); at.append(safe(f.server.prettyName)); for (const p of path.slice(0, -1)) at.append(p);
      if (!at.exists()) at.create(Ci.nsIFile.DIRECTORY_TYPE, 0o700); at.append(path.at(-1) + ".mbox"); at.createUnique(Ci.nsIFile.NORMAL_FILE_TYPE, 0o600);
      out = Cc["@mozilla.org/network/file-output-stream;1"].createInstance(Ci.nsIFileOutputStream); out.init(at, 0x02 | 0x10, 0o600, 0);
      const put = s => { for (let i = 0; i < s.length;) { const k = out.write(s.slice(i, i + 65536), Math.min(65536, s.length - i)); if (!k) throw new Error("the file could not be written"); i += k; } };
      const l = [...f.messages].filter(h => !(h.flags & (M.Expunged | M.IMAPDeleted))); let n = 0;
      for (const h of l) {
        if (o.stop()) break; o.progress(name, ++n, l.length, i, folders.length); let s; try { s = await source(f, h); } catch (e) { bad = true; console.error("export: " + name, e); continue; }
        s = s.replace(/\r\n/g, "\n").replace(/^From [^\n]*\n/, ""); const e = s.indexOf("\n\n") + 1 || s.length; s = (s.slice(0, e).replace(/^(X-Mozilla-Status2?|X-Mozilla-Keys|Status):[^\n]*\n/gim, "") + s.slice(e)).replace(/^(>*From )/gm, ">$1");
        put(`From - ${stamp(h.date)}\nX-Mozilla-Status: ${(h.flags & 0xffff & (M.Read | M.Replied | M.Marked | M.Forwarded)).toString(16).padStart(4, "0")}\nStatus: ${h.isRead ? "RO" : "O"}\n${s}${s.endsWith("\n") ? "" : "\n"}\n`); res.count++;
      }
    } catch (e) { bad = true; res.error = e; console.error("export: " + name, e); } finally { try { out?.close(); } catch (e) { bad = true; } }
    if (bad) res.bad.push(name);
  }
  return res;
}
