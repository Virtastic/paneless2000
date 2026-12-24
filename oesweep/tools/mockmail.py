#!/usr/bin/env python3
"""Mock IMAP (1143) + SMTP (1025) server on 127.0.0.1 with invented mail and a Gmail-like folder list.
User alex@example.com, password test-password. Sent mail lands in INBOX of the mock if addressed to alex, and is logged.
Control port 1199: one line per command: 'new' (deliver a message), 'slow N' (delay fetches), 'fail on|off' (login fails), 'dump'."""
import datetime, email, email.policy, email.utils, re, socketserver, sys, threading, time
from email.message import EmailMessage
USER, PW = "alex@example.com", "test-password"
lock = threading.RLock(); state = {"slow": 0, "fail": False}
class Box:
    def __init__(s, name, flags=""): s.name, s.flags, s.uv, s.next, s.msgs = name, flags, 1000, 1, []
    def add(s, raw, flags=(), date=None):
        s.msgs.append({"uid": s.next, "raw": raw, "flags": set(flags), "date": date or datetime.datetime.now()}); s.next += 1; return s.next - 1
unsub = set()
boxes = {b.name: b for b in [Box("INBOX", r"\HasNoChildren"), Box("[Gmail]", r"\HasChildren \Noselect"),
    Box("[Gmail]/All Mail", r"\All \HasNoChildren"), Box("[Gmail]/Drafts", r"\Drafts \HasNoChildren"),
    Box("[Gmail]/Important", r"\HasNoChildren \Important"), Box("[Gmail]/Sent Mail", r"\HasNoChildren \Sent"),
    Box("[Gmail]/Spam", r"\HasNoChildren \Junk"), Box("[Gmail]/Starred", r"\Flagged \HasNoChildren"),
    Box("[Gmail]/Trash", r"\HasNoChildren \Trash"), Box("Receipts", r"\HasNoChildren")]}
TZ = datetime.timezone(datetime.timedelta(hours=-5))
def mk(frm, subj, when, body, html=None, prio=None, att=None, to="Alex Morgan <alex@example.com>", mid=None, ref=None, cc=None):
    m = EmailMessage(policy=email.policy.SMTP); m["From"] = frm; m["To"] = to
    if cc: m["Cc"] = cc
    m["Subject"] = subj; d = datetime.datetime(*when, tzinfo=TZ); m["Date"] = email.utils.format_datetime(d)
    m["Message-ID"] = mid or "<%s@example.com>" % re.sub(r"\W+", ".", subj + str(d.timestamp()))
    if ref: m["In-Reply-To"] = ref; m["References"] = ref
    if prio: m["X-Priority"] = str(prio)
    m.set_content(body)
    if html: m.add_alternative(html, subtype="html")
    if att: m.add_attachment(att[1], maintype=att[2], subtype=att[3], filename=att[0])
    return m.as_bytes(), d
R = r"\Seen"; I = boxes["INBOX"]
def put(box, fl, *a, **k):
    raw, d = mk(*a, **k); return boxes[box].add(raw, fl, d)
put("INBOX", [R], "Microsoft Outlook Express Team <msoe@example.com>", "Welcome to Outlook Express 5", (2000, 12, 18, 8, 2), "The solution for all your messaging needs.\n")
put("INBOX", [R], "Pat Winters <pat@example.net>", "Quarterly numbers", (2000, 12, 19, 10, 41), "Alex,\n\nThe numbers for the third quarter are attached. Please have a look before Friday.\n\nPat\n", att=("Q3.xls", b"\xd0\xcf\x11\xe0" + b"x" * 24000, "application", "vnd.ms-excel"))
put("INBOX", [R, r"\Flagged"], "Dana Fields <dana@example.org>", "Lunch on Thursday?", (2000, 12, 20, 12, 5), "Are you free for lunch on Thursday? The usual place at 12:30.\n\nDana\n", mid="<lunch1@example.org>")
put("INBOX", [R, r"\Answered"], "Pat Winters <pat@example.net>", "Server maintenance Saturday", (2000, 12, 20, 16, 30), "The file server will be down on Saturday from 8 AM to noon.\n", prio=1)
put("INBOX", [], "Dana Fields <dana@example.org>", "Re: Lunch on Thursday?", (2000, 12, 21, 9, 12), "Make that 1:00, the meeting runs late.\n\nDana\n", ref="<lunch1@example.org>")
put("INBOX", [R, "$Forwarded"], "Kim Larsen <kim@example.com>", "Holiday schedule", (2000, 12, 21, 11, 48), "The office is closed on December 25 and January 1.\n", cc="Sam Ortiz <sam@example.com>")
put("INBOX", [], "Weekly Digest <digest@example.net>", "Your weekly digest", (2000, 12, 21, 18, 0), "Plain text part.\n", html='<html><body><h2>Weekly digest</h2><p>This message links to a picture on the Internet:</p><img src="http://pictures.example.net/banner.gif" width="200" height="60"><p><b>Top stories</b> and more.</p><script>document.title="x"</script></body></html>')
put("INBOX", [R], "Lee Chandler <lee@example.org>", "Directions to the cabin", (2000, 12, 22, 7, 55), "Take exit 14, then follow the lake road for six miles. The key is under the blue flowerpot.\n\nSee you there,\nLee\n", att=("map.gif", b"GIF89a\x01\x00\x01\x00\x80\x00\x00\xff\xff\xff\x00\x00\x00!\xf9\x04\x01\x00\x00\x00\x00,\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02D\x01\x00;", "image", "gif"))
put("INBOX", [], "Dana Fields <dana@example.org>", "Photos from the party", (2000, 12, 22, 9, 15), "Here are the photos I promised. The one by the tree came out best.\n\nDana\n", prio=5)
put("[Gmail]/Sent Mail", [R], "Alex Morgan <alex@example.com>", "Re: Server maintenance Saturday", (2000, 12, 20, 17, 2), "Thanks for the warning.\n", to="Pat Winters <pat@example.net>")
put("[Gmail]/Spam", [], "Win Big <win@example.net>", "You have been selected", (2000, 12, 21, 3, 3), "Not a real offer.\n")
put("Receipts", [R], "Book Store <orders@example.com>", "Your order has shipped", (2000, 12, 15, 14, 20), "Order 1001 has shipped.\n")
def log(*a): print(time.strftime("%H:%M:%S"), *a, flush=True)
listeners = []
def q(s): return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'
def uq(s): return re.sub(r"\\(.)", r"\1", s[1:-1]) if s.startswith('"') else s
def rset(spec, vals):
    top = max(vals, default=0); out = set()
    for p in spec.split(","):
        a, _, b = p.partition(":"); a = top if a == "*" else int(a); b = a if not _ else (top if b == "*" else int(b))
        lo, hi = min(a, b), max(a, b); out |= {v for v in vals if lo <= v <= hi}
    return out
def params(m): return "NIL" if not m.get_params() or len(m.get_params()) < 2 else "(" + " ".join(q(k) + " " + q(v) for k, v in m.get_params()[1:]) + ")"
def bstruct(m):
    if m.is_multipart(): return "(" + "".join(bstruct(p) for p in m.get_payload()) + " " + q(m.get_content_subtype()) + " " + params(m) + " NIL NIL)"
    b = m.get_payload() or ""; d = "NIL"
    if m.get_content_disposition(): d = '("%s" ("filename" %s))' % (m.get_content_disposition(), q(m.get_filename() or ""))
    ln = " %d" % b.count("\n") if m.get_content_maintype() == "text" else ""
    return "(%s %s %s NIL NIL %s %d%s NIL %s NIL)" % (q(m.get_content_maintype()), q(m.get_content_subtype()), params(m), q(m.get("Content-Transfer-Encoding", "7bit")), len(b), ln, d)
def section(raw, sec):
    h, _, b = raw.partition(b"\r\n\r\n"); h += b"\r\n\r\n"; u = sec.upper()
    if sec == "": return raw
    if u == "HEADER": return h
    if u == "TEXT": return b
    m = re.match(r"HEADER\.FIELDS(\.NOT)? \((.*)\)", u)
    if m:
        want = {x.strip('"') for x in m[2].split()}; keep = []; cur = False
        for l in h.decode("utf-8", "replace").split("\r\n"):
            if l[:1] in " \t" and l: cur and keep.append(l)
            else: cur = bool(l) and ((l.split(":")[0].upper() in want) != bool(m[1])); cur and keep.append(l)
        return ("\r\n".join(keep) + "\r\n\r\n").encode()
    msg = email.message_from_bytes(raw); mime = u.endswith(".MIME"); path = [int(x) for x in re.findall(r"\d+", sec)]
    for p in path:
        if msg.is_multipart(): msg = msg.get_payload()[p - 1]
    if mime: return ("".join("%s: %s\r\n" % kv for kv in msg.items()) + "\r\n").encode()
    return (msg.as_bytes().partition(b"\n\n")[2] if msg.is_multipart() else (msg.get_payload() or "").encode()).replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
class IMAP(socketserver.StreamRequestHandler):
    def w(s, *l):
        for x in l: s.wfile.write((x if isinstance(x, bytes) else x.encode()) + b"\r\n")
        s.wfile.flush()
    def handle(s):
        s.box = None; s.auth = False; s.w("* OK Mock IMAP ready"); s.known = []
        while True:
            line = b""
            while True:
                l = s.rfile.readline()
                if not l: return
                line += l
                m = re.search(rb"\{(\d+)(\+?)\}\r\n$", l)
                if not m: break
                if not m[2]: s.w("+ ok")
                line = line[:-2 - len(m[0]) + 2] + b"\x01" + s.rfile.read(int(m[1])) + b"\x02"
            line = line.rstrip(b"\r\n")
            if not line: continue
            try: s.do(line)
            except Exception as e:
                import traceback; traceback.print_exc(); s.w(line.split(b" ")[0] + b" BAD " + repr(e).encode())
    def fresh(s):
        if s.box and len(s.box.msgs) != len(s.known):
            uids = [m["uid"] for m in s.box.msgs]
            for i in range(len(s.known) - 1, -1, -1):
                if s.known[i] not in uids: s.w("* %d EXPUNGE" % (i + 1)); s.known.pop(i)
            if len(uids) != len(s.known): s.known = uids; s.w("* %d EXISTS" % len(uids))
    def do(s, line):
        lit = re.search(rb"\x01(.*)\x02", line, re.S); lit = lit and lit[1]
        txt = re.sub(rb"\x01(.*?)\x02", lambda m: b"" if len(m[1]) > 200 or b"\n" in m[1] else b'"' + m[1] + b'"', line, flags=re.S).decode("utf-8", "replace")
        tag, _, rest = txt.partition(" "); cmd, _, a = rest.partition(" "); C = cmd.upper(); ok = lambda t="done": s.w("%s OK %s" % (tag, t))
        log("IMAP", C, a if C != "LOGIN" else "***")
        if C == "CAPABILITY": s.w("* CAPABILITY IMAP4rev1 AUTH=PLAIN AUTH=XOAUTH2 SPECIAL-USE UIDPLUS MOVE IDLE NAMESPACE CHILDREN UNSELECT ID"); ok()
        elif C == "NOOP": s.fresh(); ok()
        elif C == "ID": s.w('* ID ("name" "mock")'); ok()
        elif C == "LOGOUT": s.w("* BYE bye"); ok()
        elif C in ("LOGIN", "AUTHENTICATE"):
            if C == "LOGIN": u, p = [uq(x) for x in re.findall(r'"(?:[^"\\]|\\.)*"|\S+', a)][:2]
            else:
                import base64
                p2 = a.split(" ")
                if len(p2) < 2: s.w("+ "); r = s.rfile.readline().strip()
                else: r = p2[1].encode()
                if "XOAUTH2" in a.upper():
                    f = dict(x.split("=", 1) for x in base64.b64decode(r).decode().split("\1") if "=" in x); u = USER if f["user"].split("@")[0] == "alex" else f["user"]; p = PW if f.get("auth", "").replace("Bearer ", "") in TOKENS else ""; log("IMAP XOAUTH2 user=" + f["user"], "token ok" if p else "bad token")
                else: _, u, p = base64.b64decode(r).decode().split("\0")
            if state["fail"] or (u, p) not in ((USER, PW), ("alex", PW)): s.w("%s NO [AUTHENTICATIONFAILED] Invalid credentials" % tag); return
            s.auth = True; ok("LOGIN completed")
        elif not s.auth: s.w(tag + " NO not logged in")
        elif C == "NAMESPACE": s.w('* NAMESPACE (("" "/")) NIL NIL'); ok()
        elif C in ("LIST", "LSUB", "XLIST"):
            pat = [uq(x) for x in re.findall(r'"(?:[^"\\]|\\.)*"|[^\s()]+', re.sub(r"\(.*?\)", "", a))][:2]; full = (pat[0] + pat[1]) if len(pat) > 1 else "*"
            rx = re.compile("^" + re.escape(full).replace(r"\*", ".*").replace("%", "[^/]*") + "$", re.I)
            if full == "": s.w('* LIST (\\Noselect) "/" ""')
            for b in list(boxes.values()):
                if rx.match(b.name) and not (C == "LSUB" and b.name in unsub): s.w('* %s (%s) "/" %s' % (C, b.flags, q(b.name)))
            ok()
        elif C in ("SELECT", "EXAMINE"):
            n = uq(a.split(" (")[0].strip()); b = boxes.get("INBOX" if n.upper() == "INBOX" else n)
            if not b or "Noselect" in b.flags: s.w(tag + " NO no such mailbox"); return
            s.box = b; s.known = [m["uid"] for m in b.msgs]
            s.w("* FLAGS (\\Answered \\Flagged \\Draft \\Deleted \\Seen $Forwarded $MDNSent)", "* OK [PERMANENTFLAGS (\\Answered \\Flagged \\Draft \\Deleted \\Seen \\*)] ok",
                "* %d EXISTS" % len(b.msgs), "* 0 RECENT", "* OK [UIDVALIDITY %d] ok" % b.uv, "* OK [UIDNEXT %d] ok" % b.next); ok("[READ-WRITE] done")
        elif C == "STATUS":
            n = uq(re.match(r'"(?:[^"\\]|\\.)*"|\S+', a)[0]); b = boxes.get("INBOX" if n.upper() == "INBOX" else n)
            if not b: s.w(tag + " NO"); return
            s.w("* STATUS %s (MESSAGES %d UIDNEXT %d UIDVALIDITY %d UNSEEN %d RECENT 0)" % (q(b.name), len(b.msgs), b.next, b.uv, sum(R not in m["flags"] for m in b.msgs))); ok()
        elif C in ("CREATE", "DELETE", "SUBSCRIBE", "UNSUBSCRIBE", "RENAME"):
            n = [uq(x) for x in re.findall(r'"(?:[^"\\]|\\.)*"|\S+', a)]
            if C == "CREATE": boxes.setdefault(n[0], Box(n[0], r"\HasNoChildren"))
            if C == "UNSUBSCRIBE": unsub.add(n[0])
            if C == "SUBSCRIBE": unsub.discard(n[0])
            if C == "DELETE": boxes.pop(n[0], None)
            if C == "RENAME": b = boxes.pop(n[0]); b.name = n[1]; boxes[n[1]] = b
            ok()
        elif C == "APPEND":
            n = uq(re.match(r'"(?:[^"\\]|\\.)*"|\S+', a)[0]); b = boxes.get("INBOX" if n.upper() == "INBOX" else n); fl = re.search(r"\(([^)]*)\)", a)
            u = b.add(lit, fl[1].split() if fl else []); s.w("%s OK [APPENDUID %d %d] done" % (tag, b.uv, u))
        elif C == "IDLE":
            s.w("+ idling"); s.connection.settimeout(1)
            while True:
                try: l = s.rfile.readline(); break
                except (TimeoutError, OSError):
                    s.rfile = s.connection.makefile("rb"); s.fresh()
            s.connection.settimeout(None); ok()
        elif C in ("CLOSE", "UNSELECT"):
            if C == "CLOSE": s.box.msgs = [m for m in s.box.msgs if r"\Deleted" not in m["flags"]]
            s.box = None; ok()
        elif C == "CHECK": ok()
        elif C == "EXPUNGE": s.expunge(None); ok()
        elif C in ("UID", "FETCH", "STORE", "SEARCH", "COPY", "MOVE"):
            uid = C == "UID"
            if uid: cmd, _, a = a.partition(" "); C = cmd.upper()
            ms = s.box.msgs
            if C == "SEARCH":
                sel = ms if "UNSEEN" not in a.upper() else [m for m in ms if R not in m["flags"]]
                if "UNDELETED" in a.upper(): sel = [m for m in sel if r"\Deleted" not in m["flags"]]
                s.w("* SEARCH " + " ".join(str(m["uid"] if uid else ms.index(m) + 1) for m in sel)); ok(); return
            if C == "EXPUNGE": s.expunge(rset(a, [m["uid"] for m in ms])); ok(); return
            spec, _, a = a.partition(" "); pick = rset(spec, [m["uid"] for m in ms] if uid else range(1, len(ms) + 1))
            sel = [(i + 1, m) for i, m in enumerate(ms) if (m["uid"] if uid else i + 1) in pick]
            if C == "FETCH":
                for i, m in sel:
                    if state["slow"]: time.sleep(state["slow"])
                    out = ["UID %d" % m["uid"]] if uid else []; blob = b""; parts = []
                    U = a.upper()
                    if "FLAGS" in U: out.append("FLAGS (%s)" % " ".join(sorted(m["flags"])))
                    if "RFC822.SIZE" in U: out.append("RFC822.SIZE %d" % len(m["raw"]))
                    if "INTERNALDATE" in U: out.append('INTERNALDATE "%s"' % m["date"].strftime("%d-%b-%Y %H:%M:%S -0500"))
                    if "BODYSTRUCTURE" in U: out.append("BODYSTRUCTURE " + bstruct(email.message_from_bytes(m["raw"])))
                    blob = " ".join(out).encode()
                    for sec, pa in re.findall(r"BODY(?:\.PEEK)?\[([^\]]*)\](?:<([\d.]+)>)?", a, re.I):
                        d = section(m["raw"], sec); st = ""
                        if pa: x, y = map(int, pa.split(".")); d = d[x:x + y]; st = "<%d>" % x
                        blob += b" BODY[%s]%s {%d}\r\n" % (sec.encode(), st.encode(), len(d)) + d
                    if re.search(r"BODY\[", a, re.I): m["flags"].add(R)
                    s.w(b"* %d FETCH (" % i + blob.lstrip() + b")")
                ok()
            elif C == "STORE":
                op, _, f = a.partition(" "); f = set(f.strip("() ").split())
                for i, m in sel:
                    if op[0] == "+": m["flags"] |= f
                    elif op[0] == "-": m["flags"] -= f
                    else: m["flags"] = f
                    if "SILENT" not in op.upper(): s.w("* %d FETCH (%sFLAGS (%s))" % (i, "UID %d " % m["uid"] if uid else "", " ".join(sorted(m["flags"]))))
                ok()
            else:
                b = boxes.get("INBOX" if uq(a.strip()).upper() == "INBOX" else uq(a.strip()))
                if not b: s.w(tag + " NO [TRYCREATE] no such mailbox"); return
                new = [b.add(m["raw"], m["flags"], m["date"]) for _, m in sel]
                cu = "[COPYUID %d %s %s]" % (b.uv, ",".join(str(m["uid"]) for _, m in sel), ",".join(map(str, new)))
                if C == "MOVE": s.w("* OK " + cu); s.expunge({m["uid"] for _, m in sel}, True); ok()
                else: ok(cu + " done")
        else: s.w(tag + " BAD unknown")
    def expunge(s, uids, force=False):
        for i in range(len(s.box.msgs) - 1, -1, -1):
            m = s.box.msgs[i]
            if (uids is None or m["uid"] in uids) and (force or r"\Deleted" in m["flags"]): s.box.msgs.pop(i); s.known.pop(i); s.w("* %d EXPUNGE" % (i + 1))
class SMTP(socketserver.StreamRequestHandler):
    def handle(s):
        w = lambda x: (s.wfile.write(x.encode() + b"\r\n"), s.wfile.flush()); w("220 mock"); to = []
        while (l := s.rfile.readline()):
            c = l.decode("utf-8", "replace").strip(); U = c.upper(); log("SMTP", c[:200] if not U.startswith("AUTH") else "AUTH")
            if U.startswith(("EHLO", "HELO")): w("250-mock\r\n250-AUTH PLAIN LOGIN XOAUTH2\r\n250 8BITMIME")
            elif U.startswith("AUTH"): w("235 ok")
            elif U.startswith("RCPT"): to.append(c); w("250 ok") if "bounce@" not in c else w("550 5.1.1 no such user")
            elif U == "DATA":
                w("354 go"); d = b""
                while (l := s.rfile.readline()) not in (b".\r\n", b""): d += l[1:] if l.startswith(b"..") else l
                if state["slow"]: time.sleep(state["slow"])
                log("SMTP-DATA\n" + d.decode("utf-8", "replace")); w("250 ok")
                if any("alex@" in t for t in to): I.add(d)
                to = []
            elif U == "QUIT": w("221 bye"); return
            else: w("250 ok")
class CTL(socketserver.StreamRequestHandler):
    def handle(s):
        for l in s.rfile:
            c = l.decode().split()
            if c[0] == "new":
                n = datetime.datetime.now(); raw, d = mk("Kim Larsen <kim@example.com>", "New message %s" % n.strftime("%H:%M:%S"), (2000, 12, 22, n.hour, n.minute), "Just arrived.\n"); I.add(raw, [], d)
            elif c[0] == "slow": state["slow"] = float(c[1])
            elif c[0] == "fail": state["fail"] = c[1] == "on"
            elif c[0] == "dump":
                for b in boxes.values():
                    for m in b.msgs: s.wfile.write(("%s\t%d\t%s\t%s\n" % (b.name, m["uid"], " ".join(sorted(m["flags"])), email.message_from_bytes(m["raw"])["Subject"])).encode())
            s.wfile.write(b"ok\n"); s.wfile.flush()
TOKENS = {"test-access-token"}
class POP(socketserver.StreamRequestHandler):
    def handle(s):
        w = lambda x: (s.wfile.write((x if isinstance(x, bytes) else x.encode()) + b"\r\n"), s.wfile.flush()); w("+OK mock"); u = ""
        while (l := s.rfile.readline()):
            c = l.decode().strip().split(" "); C = c[0].upper(); log("POP3", C if C == "PASS" else l.decode().strip())
            if C == "CAPA": w("+OK\r\nUSER\r\nUIDL\r\nTOP\r\nSASL PLAIN\r\n.")
            elif C == "AUTH" and len(c) == 1: w("+OK\r\nPLAIN\r\n.")
            elif C == "AUTH":
                import base64
                if len(c) < 3: w("+ "); r = s.rfile.readline().strip()
                else: r = c[2]
                _, u, p = base64.b64decode(r).decode().split("\0"); w("+OK" if (u, p) in ((USER, PW), ("alex", PW)) and not state["fail"] else "-ERR [AUTH] no")
            elif C == "USER": u = c[1]; w("+OK")
            elif C == "PASS": w("+OK" if (u, c[1]) in ((USER, PW), ("alex", PW)) and not state["fail"] else "-ERR [AUTH] no")
            elif C == "STAT": w("+OK %d %d" % (len(I.msgs), sum(len(m["raw"]) for m in I.msgs)))
            elif C == "LIST" and len(c) == 1: w("+OK\r\n" + "".join("%d %d\r\n" % (k + 1, len(m["raw"])) for k, m in enumerate(I.msgs)) + ".")
            elif C == "UIDL" and len(c) == 1: w("+OK\r\n" + "".join("%d u%d\r\n" % (k + 1, m["uid"]) for k, m in enumerate(I.msgs)) + ".")
            elif C == "RETR": w(b"+OK\r\n" + I.msgs[int(c[1]) - 1]["raw"].rstrip() + b"\r\n.")
            elif C == "QUIT": w("+OK"); return
            else: w("+OK")
GROUPS = {"comp.test.windows": "Windows talk", "comp.test.mail": "Mail programs", "rec.test.photo": "Photographs", "alt.test.misc": "Everything else"}
class NNTP(socketserver.StreamRequestHandler):
    def handle(s):
        w = lambda x: (s.wfile.write(x.encode() + b"\r\n"), s.wfile.flush()); w("200 mock news"); u = ""; ok = False; need = s.server.need
        while (l := s.rfile.readline()):
            c = l.decode().strip().split(" "); C = c[0].upper(); log("NNTP", l.decode().strip() if "PASS" not in l.decode().upper() else "AUTHINFO PASS ***")
            if C == "AUTHINFO":
                if c[1].upper() == "USER": u = c[2]; w("381 more")
                else: ok = (u, c[2]) == ("alex", PW); w("281 ok" if ok else "481 no")
            elif C == "CAPABILITIES": w("101 list\r\nVERSION 2\r\nREADER\r\nLIST ACTIVE NEWSGROUPS\r\n.")
            elif need and not ok and C not in ("QUIT", "MODE"): w("480 auth")
            elif C == "MODE": w("200 ok")
            elif C == "LIST" and len(c) > 1 and c[1].upper() == "NEWSGROUPS": w("215 list\r\n" + "".join("%s\t%s\r\n" % g for g in GROUPS.items()) + ".")
            elif C == "LIST": w("215 list\r\n" + "".join("%s 2 1 y\r\n" % g for g in GROUPS) + ".")
            elif C == "GROUP": w("211 2 1 2 " + c[1] if c[1] in GROUPS else "411 no")
            elif C in ("XOVER", "OVER"): w("224 ok\r\n" + "".join("%d\tPost %d\tPat Winters <pat@example.net>\tThu, 21 Dec 2000 10:0%d:00 -0500\t<n%d@example.net>\t\t120\t3\t\r\n" % (n, n, n, n) for n in (1, 2)) + ".")
            elif C in ("ARTICLE", "HEAD", "BODY"): w("220 1 <n1@example.net>\r\nFrom: Pat Winters <pat@example.net>\r\nSubject: Post 1\r\nDate: Thu, 21 Dec 2000 10:01:00 -0500\r\nMessage-ID: <n1@example.net>\r\nNewsgroups: comp.test.windows\r\n\r\nHello group.\r\n.")
            elif C == "QUIT": w("205 bye"); return
            elif C in ("XHDR", "XPAT"): w("221 ok\r\n.")
            else: w("500 what")
import http.server, urllib.parse
class WEB(http.server.BaseHTTPRequestHandler):
    """autoconfig for example.com (port 80) and the made-up OAuth provider https://oauth.test.test (port 443)"""
    def log_message(s, *a): pass
    def out(s, code, body, ct="text/html", h=()):
        s.send_response(code); s.send_header("Content-Type", ct); [s.send_header(*x) for x in h]; s.send_header("Content-Length", str(len(body))); s.end_headers(); s.wfile.write(body.encode())
    def do_GET(s):
        u = urllib.parse.urlparse(s.path); q1 = dict(urllib.parse.parse_qsl(u.query)); host = (s.headers.get("Host") or "").split(":")[0]; log("HTTP GET", host, u.path, {k: v for k, v in q1.items() if k in ("client_id", "scope", "redirect_uri", "login_hint")})
        if u.path.endswith("config-v1.1.xml") and "example.com" in host:
            srv = lambda k, t, h, p, sec, au: '<%s type="%s"><hostname>%s</hostname><port>%d</port><socketType>%s</socketType><username>%%EMAILADDRESS%%</username><authentication>%s</authentication></%s>' % (k, t, h, p, sec, au, k)
            s.out(200, '<?xml version="1.0"?><clientConfig version="1.1"><emailProvider id="example.com"><domain>example.com</domain><displayName>Example Mail</displayName>' + srv("incomingServer", "imap", "imap.example.com", 993, "SSL", "password-cleartext") + srv("incomingServer", "pop3", "pop.example.com", 995, "SSL", "password-cleartext") + srv("outgoingServer", "smtp", "smtp.example.com", 465, "SSL", "password-cleartext") + "</emailProvider></clientConfig>", "text/xml")
        elif u.path == "/form":
            back = q1["redirect_uri"] + "?" + urllib.parse.urlencode({"code": "test-code", "state": q1.get("state", "")})
            s.out(200, "<html><head><title>Sign in - Test Provider</title></head><body style='font:16px Arial;margin:40px'><h2>Test Provider</h2><p>Sign in as %s</p><p><a id='ok' href='%s'>Allow</a></p></body></html>" % (q1.get("login_hint", ""), back.replace("&", "&amp;")))
        else: s.out(404, "not here")
    # contacts of the made-up provider: a small CardDAV server (https://test.test)
    CARDS = {"/dav/book/1.vcf": "BEGIN:VCARD\r\nVERSION:3.0\r\nUID:mock-1\r\nFN:Olive Green\r\nN:Green;Olive;;;\r\nEMAIL;TYPE=INTERNET:olive@example.net\r\nTEL;TYPE=WORK:555-0170\r\nEND:VCARD\r\n", "/dav/book/2.vcf": "BEGIN:VCARD\r\nVERSION:3.0\r\nUID:mock-2\r\nFN:Peter Gray\r\nN:Gray;Peter;;;\r\nEMAIL;TYPE=INTERNET:peter@example.net\r\nEND:VCARD\r\n"}
    def dav(s, items):
        r = "".join("<d:response><d:href>%s</d:href><d:propstat><d:prop>%s</d:prop><d:status>HTTP/1.1 200 OK</d:status></d:propstat></d:response>" % i for i in items)
        s.out(207, '<?xml version="1.0"?><d:multistatus xmlns:d="DAV:" xmlns:card="urn:ietf:params:xml:ns:carddav" xmlns:cs="http://calendarserver.org/ns/">' + r + "</d:multistatus>", "application/xml")
    def do_PROPFIND(s):
        s.rfile.read(int(s.headers.get("Content-Length") or 0)); ok = s.headers.get("Authorization") == "Bearer test-access-token"; log("DAV PROPFIND", s.path, "signed in" if ok else "no token", "depth", s.headers.get("Depth"))
        if not ok: s.out(401, "", h=[("WWW-Authenticate", "Bearer")]); return
        esc = lambda t: t.replace("&", "&amp;").replace("<", "&lt;")
        if s.path in ("/.well-known/carddav", "/"): s.dav([("/", "<d:current-user-principal><d:href>/dav/me/</d:href></d:current-user-principal>")])
        elif s.path == "/dav/me/": s.dav([("/dav/me/", "<card:addressbook-home-set><d:href>/dav/</d:href></card:addressbook-home-set>")])
        elif s.path == "/dav/": s.dav([("/dav/book/", "<d:resourcetype><d:collection/><card:addressbook/></d:resourcetype><d:displayname>Address Book</d:displayname><d:current-user-privilege-set><d:privilege><d:read/></d:privilege><d:privilege><d:write/></d:privilege></d:current-user-privilege-set>")])
        elif s.path == "/dav/book/": s.dav([("/dav/book/", "<d:resourcetype><d:collection/><card:addressbook/></d:resourcetype><d:sync-token>t1</d:sync-token>")] + ([] if s.headers.get("Depth") == "0" else [(h, "<d:resourcetype/><d:getetag>%d</d:getetag>" % len(v)) for h, v in s.CARDS.items()]))
        else: s.out(404, "not here")
    def do_REPORT(s):
        b = s.rfile.read(int(s.headers.get("Content-Length") or 0)).decode(); log("DAV REPORT", s.path, "sync" if "sync-collection" in b else "multiget")
        if "sync-collection" in b: s.dav([]); return
        s.dav([(h, "<d:getetag>%d</d:getetag><card:address-data>%s</card:address-data>" % (len(v), v)) for h, v in s.CARDS.items() if h in b])
    def do_PUT(s):
        v = s.rfile.read(int(s.headers.get("Content-Length") or 0)).decode(); s.CARDS[s.path] = v; log("DAV PUT", s.path, [l for l in v.splitlines() if l.startswith("FN")]); s.out(201, "", h=[("ETag", str(len(v)))])
    def do_DELETE(s): s.CARDS.pop(s.path, None); log("DAV DELETE", s.path); s.out(204, "")
    def do_POST(s):
        b = dict(urllib.parse.parse_qsl(s.rfile.read(int(s.headers.get("Content-Length") or 0)).decode())); log("HTTP POST", s.path, sorted(b)); s.out(200, '{"access_token":"test-access-token","refresh_token":"test-refresh-token","expires_in":3600,"token_type":"Bearer","scope":"test_mail test_addressbook test_calendar"}', "application/json")
class S(socketserver.ThreadingTCPServer): allow_reuse_address = True; daemon_threads = True; need = False
class TLS(S):
    ctx = None
    def get_request(s):
        c, a = s.socket.accept(); return s.ctx.wrap_socket(c, server_side=True, do_handshake_on_connect=False), a
def serve(port, h, crt=None, need=False, ip="127.0.0.1"):
    try:
        sv = (TLS if crt else S)((ip, port), h)
    except OSError as e: log("port", port, e); return
    sv.need = need
    if crt:
        import ssl
        sv.ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); sv.ctx.load_cert_chain(crt)
    threading.Thread(target=sv.serve_forever, daemon=True).start()
for port, h in ((1143, IMAP), (1025, SMTP), (1199, CTL)): serve(port, h)
if len(sys.argv) > 1:                         # certificate directory: the standard ports too (needs CAP_NET_BIND_SERVICE in the sandbox)
    crt = sys.argv[1] + "/server.pem"
    for port, h in ((993, IMAP), (465, SMTP), (995, POP), (443, WEB)): serve(port, h, crt)
    serve(563, NNTP, crt, True)
    for port, h in ((80, WEB), (119, NNTP), (143, IMAP), (587, SMTP), (110, POP)): serve(port, h)
    for port, h in ((119, NNTP), (143, IMAP), (587, SMTP), (110, POP)): serve(port, h, ip="127.0.0.2")   # a provider without encryption
log("ready"); threading.Event().wait()
