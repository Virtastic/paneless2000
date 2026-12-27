"""What NetMeeting does with calls, without any window: placing, answering, refusing, passwords, meetings, hanging up.

Runs in the window thread; ui is the program (main.py) or Remote Desktop Sharing (rds.py). The network thread calls the on_... methods through Net.post."""
import functools
import re
import secrets
import traceback

from . import store
from .net import Changed, Net, choose, data_line, make_sdp, own_addresses, resolve, sockets
from .store import clean


LOCKED = "The other computer is locked. Remote Desktop Sharing works there only while its user is logged on and the computer is not locked."
PLAIN = "The other computer wants the password of Remote Desktop Sharing, but the connection is not encrypted. No password was sent.\n\nMake sure that you call the right computer, and place a secure call."
PLAIN_MEETING = "The other computer wants a password for the meeting, but the connection is not encrypted. No password was sent.\n\nTo join a meeting that has a password, place a secure call."
WAIT = "There were too many wrong passwords. Wait a few minutes, and then try again."


def address(text):
    """what somebody typed -> (user, host, port, error string number)"""
    t = text.strip()
    t = re.sub(r"^(callto|sips?|h323):(//)?", "", t, flags=re.I).rstrip("/")
    if not t:
        return "", "", 0, 308
    if len(t) > 200 or re.search(r"[\x00-\x20\"<>\\]", t):
        return "", "", 0, 810
    if re.search(r"[+=]", t) or t.count(":") > 1 or t.count("/") > 1:
        return "", "", 0, 807
    m = re.fullmatch(r"(?:([^@/]+)[@/])?([^@/:]+)(?::(\d{1,5}))?", t)
    if not m or m[3] and not 0 < int(m[3]) < 65536:
        return "", "", 0, 810
    user, host = m[1] or "", m[2]
    if re.fullmatch(r"[\d.]+", host) and not (re.fullmatch(r"\d{1,3}(\.\d{1,3}){3}", host) and all(int(x) < 256 for x in host.split("."))):
        return "", "", 0, 802
    return user, host, int(m[3] or 0), 0


def answering(fn):
    """whatever goes wrong while a call is answered ends that call: nobody waits, and nobody else is kept out by it"""
    @functools.wraps(fn)
    def run(self, c, *a, **k):
        try:
            return fn(self, c, *a, **k)
        except Exception:
            traceback.print_exc()
            p = self.parties.pop(c.id, None)
            self.net.do(self.net.drop, c)
            if p:
                self._ended(p)
            else:
                c.gone = True
                self._drop_sockets(getattr(c, "party", None))
                self.ui.stop_ring(c, False)
    return run


class Party:
    """somebody we have a call with"""

    def __init__(self, call):
        self.call, self.id, self.key, self.av, self.info = call, "", "", False, {}
        self.audio = self.video = None                                  # (their address, port, codec, payload number)
        self.asocks, self.vsocks, self.data = None, None, ""
        self.since, self.ours, self.text = 0, False, False
        self.begun = False                                              # Remote Desktop Sharing: we have got the control that comes with the logon
        self.auto, self.asked, self.trust = False, "", ""               # nobody clicked Accept; the kind of password we gave; a certificate the user has agreed to


class Phone:
    def __init__(self, post, settings, ui, media, video=True):
        self.set, self.ui, self.media, self.post = settings, ui, media, post
        self.net = Net(post, self, dict(settings.me(), ver="3.01"), settings.name)
        self.parties, self.av, self.people = {}, None, {}
        self.dnd = self.auto = False
        self.dialing, self.meeting, self.want_video, self.hosts = None, None, video, store.Hosts()
        self.away, self.told = lambda: False, set()                     # is the computer locked; who has left, said before the data line says so

    def start(self):
        """False when the ports are taken"""
        self.net.start()
        self.net.ready.wait(6)
        return not self.net.failed

    def stop(self):
        self.media.stop()
        self.net.finish()

    @property
    def conf(self):
        return self.net.conf

    def in_call(self):
        return bool(self.parties) or bool(self.meeting)

    def secure_now(self):
        """None outside a meeting"""
        if self.meeting:
            return self.meeting["secure"]
        p = next(iter(self.parties.values()), None)
        return p.call.secure if p else None

    def is_host(self):
        return bool(self.conf.room) and self.conf.host == self.conf.id

    # ---------------------------------------------------------------- meetings
    def host(self, name, password, secure, only_in, only_out, tools):
        secure = secure or bool(password)                               # no password is asked for or given over a line that others can read
        self.meeting = {"name": name, "secure": secure, "in": only_in, "out": only_out, "tools": tools, "lock": store.make_verifier(password) if password else None}
        props = {k: self.meeting[k] for k in ("name", "secure", "in", "out", "tools")}
        self.net.do(self.conf.start, True, props)

    # ---------------------------------------------------------------- calling somebody
    def audio_ok(self, secure):
        return not secure and not self.set["dataonly"] and self.av is None

    def codecs(self):
        """slow lines take the codec that needs least; "Manually configure compression settings" puts one in front"""
        order = ["opus", "g722", "pcmu", "pcma"]
        if self.set["codec_manual"] and self.set["codec"] in order:
            order.insert(0, order.pop(order.index(self.set["codec"])))
        return tuple(order[:1] if self.set["speed"] == 0 and order[0] == "opus" else order)

    def place(self, text, secure=None, gateway=False, answer=None, shown="", asked="", trust=""):
        """returns the number of an error text, or 0 when the call is on its way. The rest comes as ui.call_failed(...) or ui.connected(...)"""
        user, host, port, err = address(text)
        if gateway:
            number = re.sub(r"[\s().-]", "", text)
            if not re.fullmatch(r"\+?[\d*#]{1,20}", number):
                return 800
            if not (self.set["gateway_on"] and self.set["gateway"]):
                return 801
            user, (_u, host, port, err) = number, address(self.set["gateway"])
            if err:
                return 809
        if err:
            return err
        if self.dialing:
            return 321
        if self.meeting or self.conf.room:
            p = self.conf.props
            if p and p["out"] and not self.is_host():
                return 23
            secure = self.secure_now()
        elif secure is None:
            secure = self.set["secure_out"]
        self.dialing = d = {"text": shown or text, "raw": text, "secure": secure, "host": host, "gateway": gateway, "call": None, "stop": False, "answer": answer, "asked": asked, "trust": trust}
        self.net.loop.run_in_executor(None, self._find, d, user, host, port) if self.net.is_alive() else None
        return 0

    def _find(self, d, user, host, port):
        """(helper thread) name -> address"""
        ip = resolve(host)
        if ip and ip in own_addresses() or ip.startswith("127."):
            return self.post(self._failed, d, 332)
        if not ip:
            return self.post(self._failed, d, 809 if d["gateway"] else 803)
        self.post(self._dial, d, user, ip, port)

    def _failed(self, d, err, call=None):
        if self.dialing is d:
            self.dialing = None
            if not d["stop"]:
                self.ui.call_failed(err, d["text"], call)

    def _dial(self, d, user, ip, port):
        if d["stop"] or self.dialing is not d:
            self.dialing = None
            return
        p = Party(None)
        p.ours, p.asked, p.trust = True, d.get("asked", ""), d.get("trust", "")
        if self.audio_ok(d["secure"]):
            try:
                p.asocks = sockets()
                p.vsocks = sockets() if self.want_video and self.set["speed"] > 0 else None
            except OSError:
                pass
        a, v = p.asocks and p.asocks[1], p.vsocks and p.vsocks[1]
        words = [("X-NetMeeting", "3;meeting=%d" % bool(self.conf.links or self.meeting))]
        if d["answer"]:
            words.append(("X-NetMeeting-Answer", d["answer"]))
        want, tickets = p.trust or self.hosts.number(ip), self.hosts.tickets()

        def extra(print_):
            """(network thread) before the first word to a computer: is it the one we know?"""
            if d["secure"] and want and print_ != want:
                raise Changed(print_)
            return words + ([("X-NetMeeting-Ticket", tickets[print_])] if d["answer"] and print_ in tickets else [])

        async def go():
            try:
                c = await self.net.sip.dial(ip, port, user, d["secure"], lambda own: make_sdp(own, a, v, self.codecs(), (9, "active"), "0"), extra, free=d["gateway"])
            except Changed as e:
                return self.post(self._changed, d, p, ip, str(e))
            except Exception as e:                                       # nobody there, or it does not speak TLS
                print("call:", type(e).__name__, e)
                return self.post(self._nobody, d, p)
            self.post(self._dialed, d, p, c)
        self.net.go(go())

    def _nobody(self, d, p):
        self._drop_sockets(p)
        self._failed(d, 314)

    def _changed(self, d, p, ip, print_):
        """the certificate is not the one that this computer had: asked before anything else happens. An answer to a password question is not used again"""
        self._drop_sockets(p)
        if self.dialing is d:
            self.dialing = None
            self.ui.other_certificate(d, ip, print_)

    def trust(self, d, print_):
        """the user has read the warning and wants to go on"""
        return self.place(d["raw"], True, d["gateway"], None, d["text"], trust=print_)

    def _dialed(self, d, p, c):
        p.call = c
        c.party = p
        if d["stop"]:
            return self.net.do(c.hangup)
        d["call"] = c
        self.ui.calling(d["text"], c)

    def cancel(self):
        d = self.dialing
        if d:
            d["stop"] = True
            self.dialing = None
            if d["call"]:
                self.net.do(d["call"].hangup)
                self._drop_sockets(d["call"].party)

    def on_ringing(self, c):
        if self.dialing and self.dialing["call"] is c:
            self.ui.ringing(self.dialing["text"])

    def on_up(self, c, sdp, msg):
        """they accepted"""
        d, p = self.dialing, c.party if hasattr(c, "party") else None
        if p is None or not d or d["call"] is not c:
            if not p:                                                   # accepted before _dialed ran: come back
                return self.post(self.on_up, c, sdp, msg)
            return self.net.do(c.hangup)
        self.dialing = None
        c.name = clean(msg.get("x-netmeeting-name")) or c.name
        self.parties[c.id] = p
        if c.secure and (p.asked.startswith("rds") or p.trust and self.hosts.number(c.address)):
            self.hosts.keep(c.address, c.print)                         # only now: a password box that was only shown proves nothing
        m = data_line(sdp)
        self._media(p, sdp)
        if m and m["port"] and re.fullmatch(r"[0-9a-f]{32}", m["attr"].get("nm-key", "")):
            p.data = "wait"
            self.net.go(self.net.connect(c, c.address, m["port"], m["attr"]["nm-key"]))
        else:
            p.text = True                                               # another make of telephone: chat goes as text messages of the call
            self._foreign(p)
        self._start_media(p)
        self.ui.connected(p)

    def _foreign(self, p):
        p.id = "sip:" + p.call.id
        self.people = dict(self.people, **{p.id: {"name": p.call.name, "email": "", "location": "", "comments": "", "ver": ""}})
        self.ui.people_changed()

    # ---------------------------------------------------------------- somebody calls
    def why_not(self, c, m, meeting):
        """SIP answer and reason word for a call that is refused without a question, or None"""
        if self.dnd:
            return 480, "away"
        if self.dialing:
            return 486, "calling"
        if self.in_call():
            if meeting:
                return 486, "meeting"
            if not m:
                return 486, "busy"
            props = self.conf.props
            if props and props["in"] and not self.is_host():
                return 486, "closed"
            if self.secure_now() is not None and c.secure != self.secure_now():
                return 488, "security"
        elif self.set["secure_in"] and not c.secure:
            return 488, "secure"
        return None

    @answering
    def on_incoming(self, c, sdp, msg):
        nm = msg.get("x-netmeeting")
        m = data_line(sdp) if nm else None
        no = self.why_not(c, m, "meeting=1" in nm)
        if no:
            self.net.do(c.reject, no[0], [("X-NetMeeting-Why", no[1])])
            if no[1] == "away":
                self.ui.log(c, 1404)
            return
        lock = self.meeting and self.meeting["lock"]
        if lock:
            ok = self.net.check_password(c, lock)
            if ok == "wait":
                return self.net.do(c.reject, 480, [("X-NetMeeting-Why", "wait")])
            if ok is not True:
                return self.net.do(self.net.ask_password, c, lock, "meeting" if ok is None else "again", self.meeting["name"])
        elif self.meeting is None and not m and not choose(sdp, "audio", ("opus", "g722", "pcmu", "pcma")):
            return self.net.do(c.reject, 488)
        c.offer = sdp
        self.net.do(self.net.sip.ringing, c)
        self.ui.ring(c, bool(self.in_call()))                          # -> accept() or ignore()

    @answering
    def accept(self, c, auto=False):
        """the click on Accept. auto: "Automatically Accept Calls", so nobody is there, and neither microphone nor camera go on for this call"""
        if c.state != "incoming":
            return
        p = Party(c)
        c.party, p.auto = p, auto
        sdp = c.offer
        if self.audio_ok(c.secure):
            p.audio = self._theirs(c, sdp, "audio", self.codecs())
            p.video = self._theirs(c, sdp, "video", ("h264", "vp8")) if self.want_video else None
            try:
                p.asocks = sockets() if p.audio else None
                p.vsocks = sockets() if p.video else None
            except OSError:
                p.audio = p.video = None
        m = data_line(sdp)
        p.key = secrets.token_hex(16) if m else ""
        p.text = not m
        self.parties[c.id] = p
        used = {"audio": p.audio, "video": p.video}

        async def go():
            port = await self.net.listen(c, p.key, c.address) if m else 0
            lines, seen = [], set()
            for x in sdp["media"]:
                k = "data" if x is m else x["kind"]
                if (used.get(k) or k == "data" and x is m) and k not in seen:
                    lines.append(k)
                    seen.add(k)
                else:
                    lines.append((x["kind"], x["proto"], " ".join(x["fmt"][:8])))
            body = make_sdp(c.peer.local, p.asocks and p.asocks[1], p.vsocks and p.vsocks[1], (p.audio[2],) if p.audio else (), (port, "passive"), p.key,
                            (p.video[2],) if p.video else (), refused=lines or ("data",))
            for kind in ("audio", "video"):                             # their payload numbers, not ours
                if used[kind]:
                    from .net import AUDIO, VIDEO
                    ours, theirs = (AUDIO if kind == "audio" else VIDEO)[used[kind][2]][0], str(used[kind][3])
                    if ours != theirs:
                        body = re.sub((r"(m=%s \d+ \S+ )%s\r" % (kind, ours)).encode(), lambda q: q[1] + theirs.encode() + b"\r", body)
                        body = re.sub((r"a=(rtpmap|fmtp):%s " % ours).encode(), lambda q: b"a=" + q[1] + b":" + theirs.encode() + b" ", body)
            c.accept(body, [("X-NetMeeting", "3"), ("X-NetMeeting-Name", self.set.name)] if m else [])
            if m:
                self.net.loop.call_later(28, self.post, self._late, p)
        self.net.go(go())
        if not self.conf.room and m:
            self.net.do(self.conf.start)

    def _late(self, p):
        """the caller never opened the data connection it asked for"""
        if not p.data and self.parties.get(p.call.id) is p:
            self.on_linkfailed(p.call)

    def ignore(self, c):
        self.net.do(c.reject, 603, [("X-NetMeeting-Why", "ignored")])

    def _theirs(self, c, sdp, kind, codecs):
        """where to send: only to the computer that calls, never to an address it merely names (a gateway we chose ourselves may name another)"""
        t = choose(sdp, kind, codecs)
        return t if t and (t[0] == c.address or c.free) else None

    def on_acked(self, c):
        """now it is certain that the caller is where it says: sound and picture may start"""
        p = self.parties.get(c.id)
        if p:
            self._start_media(p)
            if p.text:
                self._foreign(p)
            self.ui.connected(p)

    def _media(self, p, sdp):
        p.audio = self._theirs(p.call, sdp, "audio", ("opus", "g722", "pcmu", "pcma")) if p.asocks else None
        p.video = self._theirs(p.call, sdp, "video", ("h264", "vp8")) if p.vsocks else None

    def _start_media(self, p):
        if self.av is None and (p.audio or p.video):
            self.av, p.av = p, True
            self.media.start(p.asocks and p.asocks[0], p.audio, p.vsocks and p.vsocks[0], p.video, p.auto or self.away())
        else:
            self._drop_sockets(p)

    def _drop_sockets(self, p):
        for s in (p.asocks, p.vsocks) if p else ():
            if s:
                s[0].close()
        if p:
            p.asocks = p.vsocks = None

    def on_changed(self, c, sdp):
        """the other telephone moved its sound (hold, transfer inside its own machine): follow, but only on the same computer"""
        p = self.parties.get(c.id)
        if p and p.av:
            a, v = self._theirs(c, sdp, "audio", ("opus", "g722", "pcmu", "pcma")), self._theirs(c, sdp, "video", ("h264", "vp8"))
            if a and p.audio and a[2] == p.audio[2]:
                p.audio = a
                self.media.move("audio", a)
            if v and p.video and v[2] == p.video[2]:
                p.video = v
                self.media.move("video", v)

    # ---------------------------------------------------------------- the end
    def on_missed(self, c):
        self.ui.stop_ring(c, True)

    def on_over(self, c, code, reason, was, msg):
        if was == "incoming":
            return self.ui.stop_ring(c, True)
        d = self.dialing
        if d and d["call"] is c:
            self._drop_sockets(c.party)
            ask = (msg.get("x-netmeeting-ask") if msg else "").split(" ")
            if code == 403 and len(ask) == 3 and re.fullmatch(r"[0-9a-f]{32}", ask[1]) and re.fullmatch(r"[0-9a-f]{32}", ask[2]) and ask[0] in ("meeting", "again", "rds", "rdsagain"):
                if not c.secure:                                        # neither Remote Desktop Sharing nor a meeting asks like that
                    return self._failed(d, PLAIN if ask[0].startswith("rds") else PLAIN_MEETING, c)
                self.dialing = None
                return self.ui.need_password(d, c, ask[0], clean(msg.get("x-netmeeting-name")), ask[1], ask[2])
            why = clean(msg.get("x-netmeeting-why")) if msg else ""
            err = {"away": 306, "calling": 349, "meeting": 338, "busy": 328, "closed": 309, "security": 811, "secure": 327, "ignored": 306, "locked": LOCKED, "wait": WAIT}.get(why)
            if err is None:
                err = 334 if code == 488 else {408: 314, 404: 805, 486: 328, 603: 306, 480: 306, 401: 325, 407: 325, 503: 314, 487: 306}.get(code, 305 if d["gateway"] is False else 325)
            return self._failed(d, err, c)
        p = self.parties.pop(c.id, None)
        if p:
            self._ended(p)

    def _ended(self, p):
        """every end of a call comes through here. The data line goes with it, and what this person could do here ends at once, not when the line says so"""
        p.call.gone = True
        self.net.do(self.net._call_over, p.call)
        if p.id and not p.id.startswith("sip:"):
            self.told.add(p.id)
            self.ui.left(p.id, self.people.get(p.id, {}))
        if self.av is p:
            self.av = None
            self.media.stop()
        self._drop_sockets(p)
        if p.id.startswith("sip:"):
            self.people = {k: v for k, v in self.people.items() if k != p.id}
        if not self.parties and not self.meeting:
            self.net.do(self.conf.reset)
        self.ui.people_changed()
        self.ui.disconnected(p)

    def hangup(self):
        self.cancel()
        self.meeting = None
        for p in list(self.parties.values()):
            self.net.do(p.call.hangup)
            self.parties.pop(p.call.id, None)
            self._ended(p)
        self.net.do(self.conf.reset)
        self.people = {}
        self.ui.people_changed()

    def desk(self, i):
        """is this the first control by the Remote Desktop Sharing of a computer that we have logged on to? True once in a call"""
        p = next((p for p in self.parties.values() if p.id == i and p.asked.startswith("rds") and p.call.secure and not p.begun), None)
        if p:
            p.begun = True
        return bool(p)

    def remove(self, i):
        """the host sends somebody out"""
        p = next((p for p in self.parties.values() if p.id == i), None)
        if p:
            self.net.do(p.call.hangup)
            self.parties.pop(p.call.id, None)
            self._ended(p)
        else:
            self.net.say({"t": "kick"}, to=i)

    # ---------------------------------------------------------------- the data connection
    def on_linked(self, c, i):
        p = self.parties.get(c.id)
        if not p:
            return self.net.do(self.conf.cut, c)                        # ended in the same moment
        p.id, p.data = i, "up"
        self.ui.data_ready(p)

    def on_linkfailed(self, c):
        p = self.parties.get(c.id)
        if p:
            p.data = "failed"
            if not p.av:                                                # nothing is left of this call
                self.parties.pop(c.id, None)
                self.net.do(c.hangup)
                self._ended(p)
                self.ui.call_failed(315, c.name, c)
            else:
                self._foreign(p)

    def on_linkdown(self, c):
        """the line is broken: the call ends with it"""
        p = self.parties.pop(c.id, None)
        if p:
            self.net.do(c.hangup)
            self._ended(p)

    def on_cut(self, c):
        self.on_linkdown(c)

    def on_people(self, people):
        self.people = dict({k: v for k, v in self.people.items() if k.startswith("sip:")}, **people)
        self.ui.people_changed()

    def on_join(self, i, info):
        self.told.discard(i)
        self.ui.joined(i, info)

    def on_leave(self, i, info):
        if i in self.told:
            return self.told.discard(i)
        self.ui.left(i, info)

    def on_text(self, c, text):
        p = self.parties.get(c.id)
        if p:
            self.ui.on_message(p.id, {"t": "chat", "text": text}, b"")

    def on_keyframe(self, c):
        p = self.parties.get(c.id)
        if p and p.av:
            self.media.keyframe()

    def on_message(self, sender, head, blob):
        if head["t"] == "kick":
            return self.hangup()
        if head["t"] == "ticket":
            p = next((p for p in self.parties.values() if p.id == sender), None)
            if p and p.asked.startswith("rds") and p.call.secure and re.fullmatch(r"[0-9a-f]{32}", str(head.get("v"))):
                self.hosts.keep(p.call.address, p.call.print, head["v"])
            return None
        self.ui.on_message(sender, head, blob)

    # -- to everybody or to one
    def say(self, h, blob=b"", to=None):
        self.net.say(h, blob, to)

    def chat(self, text, to=None):
        """also to telephones that know nothing of our data connection"""
        for p in self.parties.values():
            if p.id.startswith("sip:") and to in (None, p.id):
                self.net.do(p.call.request, "MESSAGE", text.encode(), "text/plain;charset=UTF-8")
        if not (to or "").startswith("sip:"):
            self.net.say({"t": "chat", "text": text, **({"priv": 1} if to else {})}, to=to)

    def touchtone(self, digit):
        if self.av:
            self.net.do(self.av.call.request, "INFO", ("Signal=%s\r\nDuration=160\r\n" % digit).encode(), "application/dtmf-relay")

    def answer_password(self, d, c, password, salt, nonce, kind=""):
        """the same call again, with the proof that we know the password; bound to the certificate of a secure call"""
        a = "%s %s" % (nonce, store.proof(password, salt, nonce, c.print if c.secure else ""))
        return self.place(d["raw"], d["secure"], d["gateway"], a, d["text"], kind, c.print if c.secure else "")
