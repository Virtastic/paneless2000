/* PANELESS Outlook Express: Tools > Options > Maintenance > Troubleshooting. Outlook Express wrote what it says to the servers into files
 * beside the messages: Pop3.log, Smtp.log, InetNews.log, Imap4.log (the last is written by Thunderbird itself, under a longer name). Thunderbird only shows the same
 * lines in its console; while a box is ticked they are added to the file. Thunderbird leaves names and passwords out of these lines;
 * whatever looks like one is taken out here as well. Only for this user (0600); a file over 10 MB is started afresh. */
const FILES = [[/^(mailnews\.)?pop3\b/, "mailnews.pop3", "Pop3.log"], [/^(mailnews\.)?smtp\b/, "mailnews.smtp", "Smtp.log"], [/^(mailnews\.)?nntp\b/, "mailnews.nntp", "InetNews.log"]], MAX = 10 * 1024 * 1024;
const { setTimeout } = ChromeUtils.importESModule("resource://gre/modules/Timer.sys.mjs");
const P = Services.prefs, on = k => /^(All|Debug)$/.test(P.getStringPref(k + ".loglevel", ""));
export const path = name => PathUtils.join(PathUtils.profileDir, name);

export function init(OE) {
  const waiting = new Map(), storage = Cc["@mozilla.org/consoleAPI-storage;1"].getService(Ci.nsIConsoleAPIStorage);
  const clean = t => t.replace(/^(C: )(PASS|AUTH(?:INFO PASS)?|APOP)\b[^\r\n]*/i, "$1$2 ********").replace(/^(C: )[A-Za-z0-9+/]{8,}=*$/, "$1********");
  let busy = null, again = false;
  const write = async () => {
    for (const [name, lines] of waiting) {
      waiting.delete(name);
      const p = path(name);
      try {
        const st = await IOUtils.stat(p).catch(() => null);
        if (st?.size > MAX) await IOUtils.remove(p);
        await IOUtils.writeUTF8(p, lines.join(""), { mode: "appendOrCreate" });
        if (!st || st.size > MAX) await IOUtils.setPermissions(p, 0o600);
      } catch (e) { OE.err("log " + name, e); }
    }
  };
  const flush = () => { if (busy) { again = true; return; } busy = write().finally(() => { busy = null; if (again) { again = false; flush(); } }); };
  storage.addLogEventListener(m => {
    try {
      m = m.wrappedJSObject || m;
      const [, key, name] = FILES.find(f => f[0].test(m.prefix || "")) || [];
      if (!key || !on(key)) return;
      const text = [...(m.arguments || [])].map(a => clean(String(a).replace(/\r?\n$/, ""))).join(" ");
      if (!waiting.has(name)) waiting.set(name, []);
      waiting.get(name).push(`[${new Date(m.timeStamp || Date.now()).toLocaleString("en-US", { hour12: false })}] ${text}\r\n`);
      flush();
    } catch (e) { OE.err("log", e); }
  }, Services.scriptSecurityManager.getSystemPrincipal());
  // Imap4.log-main.<number>.moz_log gets its plain name; Thunderbird goes on writing into the same file
  let tries = 0;
  const imap = async () => {
    const want = P.getIntPref("logging.IMAP", 0) > 0;
    try {
      const l = (await IOUtils.getChildren(PathUtils.profileDir)).filter(f => /[/\\]Imap4\.log-(main|child)\.\d+\.moz_log$/.test(f)), mine = want && l.find(f => f.includes(`-main.${Services.appinfo.processID}.`));
      for (const f of l) if (f != mine) await IOUtils.remove(f);
      if (mine) { await IOUtils.setPermissions(mine, 0o600); await IOUtils.move(mine, path("Imap4.log")); return; }
    } catch (e) { OE.err("log Imap4.log", e); }
    if (want && ++tries < 20) setTimeout(imap, 1000);
  };
  P.addObserver("logging.IMAP", { observe() { tries = 0; setTimeout(imap, 500); } }); setTimeout(imap, 3000);
  IOUtils.profileBeforeChange.addBlocker("paneless: troubleshooting logs", () => busy || Promise.resolve());
}
