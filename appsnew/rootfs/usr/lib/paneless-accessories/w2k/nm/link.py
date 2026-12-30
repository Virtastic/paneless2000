"""The data half of a meeting (chat, files, Whiteboard, sharing): what T.120 was for NetMeeting, over one TCP or TLS connection for each call.

A frame is 4 bytes length, 2 bytes length of the JSON head, the head, and raw bytes. The people of a meeting form a tree: whoever has several calls hands
messages on, and only for those people who really are behind the connection a message came from. A private message never goes to anybody else.
Runs in the network thread."""
import asyncio
import json
import secrets
import struct
import time

from .sip import Bucket
from .store import clean

DATA_PORT = 1503
MAX_FRAME, MAX_HEAD, MAX_PEOPLE = 600000, 40000, 32
TOOLS = ("share", "wb", "chat", "ft")
KIND = {"chat": "chat", "wb": "wb", "file": "ft", "share": "share"}      # message -> meeting tool that a host may keep to himself


class Broken(Exception):
    pass


def frame(head, blob=b""):
    h = json.dumps(head, ensure_ascii=False, separators=(",", ":")).encode()
    if len(h) > MAX_HEAD or len(h) + len(blob) > MAX_FRAME - 2:
        raise ValueError("frame too long")
    return struct.pack(">IH", len(h) + len(blob) + 2, len(h)) + h + blob


async def read_frame(r, limit=MAX_FRAME):
    n, h = struct.unpack(">IH", await r.readexactly(6))
    if not 2 + h <= n <= limit or h > MAX_HEAD:
        raise Broken("length")
    raw = await r.readexactly(n - 2)
    try:
        head = json.loads(raw[:h])
    except (ValueError, RecursionError):
        raise Broken("head")
    if not isinstance(head, dict) or not isinstance(head.get("t"), str):
        raise Broken("head")
    return head, raw[h:]


def is_id(x):
    return isinstance(x, str) and len(x) == 12 and all(c in "0123456789abcdef" for c in x)


def person(d):
    """what is known about somebody, made harmless"""
    d = d if isinstance(d, dict) else {}
    return {"name": clean(d.get("name", "")) or "Unknown", "email": clean(d.get("email", "")), "location": clean(d.get("location", "")), "comments": clean(d.get("comments", ""), 128),
            "ver": clean(d.get("ver", ""), 16)}


class Link:
    def __init__(self, conf, call, r, w):
        self.conf, self.call, self.r, self.w = conf, call, r, w
        self.id, self.behind, self.up = "", set(), False
        self.heard, self.bad, self.open = time.monotonic(), 0, 0
        self.gate, self.rate = asyncio.Event(), Bucket(600, 300)
        self.gate.set()

    def send(self, raw):
        if self.up and not self.w.is_closing():
            if self.w.transport.get_write_buffer_size() > 24 << 20:
                return self.close()                                     # it does not read any more
            self.w.write(raw)

    async def drained(self):
        try:
            await asyncio.wait_for(self.w.drain(), 30)
        except (OSError, asyncio.TimeoutError):
            self.close()

    def close(self, dead=False):
        """dead: the other side does not answer. An encrypted connection would else wait for its farewell for half a minute and more."""
        self.up = False
        if dead:
            return self.w.transport.abort()
        self.w.close()
        try:
            asyncio.get_running_loop().call_later(4, self.w.transport.abort)
        except RuntimeError:
            pass

    # the window thread is never buried under messages: at most 64 of one connection wait for it
    def begin(self):
        self.open += 1
        if self.open >= 64:
            self.gate.clear()

    def done(self):
        self.open -= 1
        if self.open < 32:
            self.gate.set()


class Conf:
    """One meeting as this computer sees it. Events go to event(name, ...); messages to message(link, sender, head, blob)."""

    def __init__(self, me, event, message):
        self.me, self.event, self.message = dict(me), event, message
        self.id, self.room, self.links, self.people = secrets.token_hex(6), "", [], {}
        self.host, self.props, self.open_tools, self.hosted = "", None, set(), False

    def start(self, host=False, props=None):
        """a meeting begins here: we are its host (always so for the called person). host: by "Host Meeting", so nobody's meeting takes the place of ours"""
        if not self.room:
            self.room, self.host, self.props, self.open_tools, self.hosted = secrets.token_hex(8), self.id, props, set(), host

    def reset(self):
        for x in list(self.links):
            self._gone(x, True)
        self.links, self.people, self.room, self.host, self.props, self.open_tools, self.hosted = [], {}, "", "", None, set(), False

    def cut(self, call):
        """this call is over, however that came: its data line lives no longer than the call, whatever the other side does with the connection"""
        for x in [x for x in self.links if x.call is call]:
            self._gone(x, True)

    def may(self, tool, who=None):
        """the host can keep a tool to himself; chat and Whiteboard are for all once he has opened them"""
        who = who or self.id
        if not self.props or who == self.host or not self.props.get("tools", {}).get(tool):
            return True
        return tool in ("chat", "wb") and tool in self.open_tools

    async def run(self, call, r, w, called):
        """a connection from the first word to the last"""
        x = Link(self, call, r, w)
        try:
            w.write(frame({"t": "hello", "id": self.id, "me": self.me, "room": self.room, "host": self.host, "props": self.props, "hosted": self.hosted, "open": sorted(self.open_tools),
                           "people": [[i, p] for i, p in self.people.items()]}))
            head, _ = await asyncio.wait_for(read_frame(r), 15)
            self._hello(x, head, called)
        except (Broken, OSError, asyncio.TimeoutError, asyncio.IncompleteReadError, KeyError, TypeError, ValueError):
            w.close()
            self.event("linkfailed", call)
            return
        beat = asyncio.get_running_loop().create_task(self._beat(x))
        try:
            while x.up:
                head, blob = await read_frame(r)
                x.heard = time.monotonic()
                await x.gate.wait()
                while not x.rate.take():
                    await asyncio.sleep(0.02)                           # a flood is read slowly, and TCP holds its sender back
                if not x.up:
                    break                                               # what was read before the call ended counts no more
                await self._got(x, head, blob)
        except (Broken, OSError, asyncio.IncompleteReadError):
            pass
        finally:
            beat.cancel()
            self._gone(x)

    async def _beat(self, x):
        while x.up:
            await asyncio.sleep(7)
            x.send(frame({"t": "ping"}))
            if time.monotonic() - x.heard > 30:
                x.close(True)

    def _hello(self, x, h, called):
        if x.call.state != "up" or x.call.gone:
            raise Broken("the call is over")
        i = h["id"]
        new = {i: person(h.get("me"))}
        for row in (h.get("people") or [])[:MAX_PEOPLE]:
            new[row[0]] = person(row[1])
        if h["t"] != "hello" or not all(is_id(k) for k in new) or self.id in new or set(new) & set(self.people) or len(new) + len(self.people) > MAX_PEOPLE:
            raise Broken("people")
        room, props = str(h.get("room") or "")[:16], h.get("props")
        theirs = bool(h.get("people") or h.get("hosted"))               # they are in a meeting already, or have opened one
        if (self.links or self.hosted) and theirs and room != self.room:
            raise Broken("two meetings")
        if not self.links and not self.hosted and room and (theirs or not called):      # we join theirs
            self.room, self.host = room, h["host"] if h.get("host") in new else i
            self.props = {"name": clean(props.get("name", "")), "secure": bool(props.get("secure")), "in": bool(props.get("in")), "out": bool(props.get("out")),
                          "tools": {t: bool((props.get("tools") or {}).get(t)) for t in TOOLS}} if isinstance(props, dict) else None
            self.open_tools = {t for t in h.get("open") or [] if t in TOOLS}
        elif not self.room:
            self.start()
        x.id, x.behind, x.up = i, set(new), True
        self.people.update(new)
        rows = [[k, p] for k, p in new.items()]
        for y in self.links:
            y.send(frame({"t": "join", "f": self.id, "people": rows}))
        self.links.append(x)
        self.event("linked", x.call, i)
        self.event("people", dict(self.people))
        for k, p in new.items():
            self.event("join", k, p)

    def _gone(self, x, quiet=False):
        """quiet: the call itself has ended, and whoever ended it says so"""
        x.close()
        if x in self.links:
            self.links.remove(x)
            self._left(x.behind, x)
            if not quiet:
                self.event("linkdown", x.call)

    def _left(self, ids, frm):
        ids = [i for i in ids if i in self.people]
        for y in self.links:
            if y is not frm:
                y.send(frame({"t": "leave", "f": self.id, "ids": ids}))
        for i in ids:
            p = self.people.pop(i)
            self.event("leave", i, p)
        self.event("people", dict(self.people))

    async def _got(self, x, h, blob):
        t, f = h["t"], h.get("f", x.id)
        if t == "ping":
            return
        if f not in x.behind and t not in ("join", "leave"):
            x.bad += 1                                                  # speaks for somebody who is not behind this connection
            if x.bad > 20:
                raise Broken("forged")
            return
        if t == "join":
            rows = [r for r in (h.get("people") or [])[:MAX_PEOPLE] if isinstance(r, list) and len(r) == 2 and is_id(r[0]) and r[0] not in self.people and r[0] != self.id]
            if len(rows) + len(self.people) > MAX_PEOPLE:
                raise Broken("people")
            rows = [[i, person(p)] for i, p in rows]
            for i, p in rows:
                x.behind.add(i)
                self.people[i] = p
                self.event("join", i, p)
            self.event("people", dict(self.people))
            return self._pass(x, {"t": "join", "f": self.id, "people": rows}, b"", None)
        if t == "leave":
            ids = [i for i in h.get("ids") or [] if isinstance(i, str) and i in x.behind and i != x.id]
            x.behind -= set(ids)
            return self._left(ids, x)
        to = h.get("to")
        if to is not None and not is_id(to):
            return
        tool = KIND.get(t)
        if tool and not self.may(tool, f):
            return                                                      # the host keeps it to himself
        if t == "tool" and f == self.host and h.get("tool") in TOOLS:
            (self.open_tools.add if h.get("on") else self.open_tools.discard)(h["tool"])
        if t == "kick" and f == self.host and to in {y.id for y in self.links}:
            self._pass(x, h, blob, to)
            self.event("cut", next(y.call for y in self.links if y.id == to))
            return
        if to in (None, self.id) and t != "kick" or t == "kick" and f == self.host and to == self.id:
            x.begin()
            self.message(x, f, h, blob)
        if to != self.id:
            await self._pass_wait(x, h, blob, to)

    def _targets(self, x, to):
        return [y for y in self.links if y is not x and (to is None or to in y.behind)]

    def _pass(self, x, h, blob, to):
        raw = frame(h, blob)
        for y in self._targets(x, to):
            y.send(raw)

    async def _pass_wait(self, x, h, blob, to):
        ys = self._targets(x, to)
        if ys:
            raw = frame(h, blob)
            for y in ys:
                y.send(raw)
                await y.drained()

    # -- what this computer says
    def say(self, h, blob=b"", to=None):
        self._pass(None, dict(h, f=self.id, **({"to": to} if to else {})), blob, to)

    async def say_wait(self, h, blob=b"", to=None):
        """for files and shared pictures: goes on when the others have taken it"""
        await self._pass_wait(None, dict(h, f=self.id, **({"to": to} if to else {})), blob, to)
