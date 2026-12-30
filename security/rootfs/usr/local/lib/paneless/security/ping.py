"""Does a window answer?  Task Manager's "Not Responding", for Windows programs as for our own: a program that reads its messages
answers _NET_WM_PING at once; one that has not for five seconds hangs (the same five seconds Windows 2000 waits)."""
import ctypes
import time

from gi.repository import GLib

HUNG = 5.0
CLIENT_MESSAGE, SUBSTRUCTURE_NOTIFY = 33, 1 << 19


class ClientMessage(ctypes.Structure):
    _fields_ = [('type', ctypes.c_int), ('serial', ctypes.c_ulong), ('send_event', ctypes.c_int), ('display', ctypes.c_void_p),
                ('window', ctypes.c_ulong), ('message_type', ctypes.c_ulong), ('format', ctypes.c_int), ('l', ctypes.c_long * 5)]


class Event(ctypes.Union):
    _fields_ = [('type', ctypes.c_int), ('client', ClientMessage), ('pad', ctypes.c_long * 24)]


HANDLER = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)


class Pinger:
    def __init__(self):
        self.asked, self.can, self.dpy = {}, {}, None      # window -> when the oldest unanswered question was asked; window -> takes questions
        try:
            x = self.x = ctypes.CDLL('libX11.so.6')
        except OSError:
            return
        x.XOpenDisplay.restype = ctypes.c_void_p
        x.XDefaultRootWindow.restype = x.XInternAtom.restype = ctypes.c_ulong
        for f, a in (('XOpenDisplay', [ctypes.c_char_p]), ('XDefaultRootWindow', [ctypes.c_void_p]), ('XConnectionNumber', [ctypes.c_void_p]),
                     ('XInternAtom', [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]), ('XSelectInput', [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_long]),
                     ('XSendEvent', [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_long, ctypes.c_void_p]),
                     ('XPending', [ctypes.c_void_p]), ('XNextEvent', [ctypes.c_void_p, ctypes.c_void_p]), ('XFlush', [ctypes.c_void_p]),
                     ('XFree', [ctypes.c_void_p]), ('XGetWMProtocols', [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_void_p, ctypes.c_void_p])):
            getattr(x, f).argtypes = a
        self.dpy = x.XOpenDisplay(None)
        if not self.dpy:
            return
        self.root = x.XDefaultRootWindow(self.dpy)
        self.protocols, self.ping = x.XInternAtom(self.dpy, b'WM_PROTOCOLS', 0), x.XInternAtom(self.dpy, b'_NET_WM_PING', 0)
        x.XSelectInput(self.dpy, self.root, SUBSTRUCTURE_NOTIFY)
        x.XFlush(self.dpy)
        # a window may close between two calls: Xlib's own handler would end Task Manager for that. GDK's handler stays in charge of GDK's connection
        x.XSetErrorHandler.restype, x.XSetErrorHandler.argtypes = ctypes.c_void_p, [ctypes.c_void_p]
        old = x.XSetErrorHandler(None)
        before = HANDLER(old) if old else None
        self.handler = HANDLER(lambda d, e: 0 if d == self.dpy or not before else before(d, e))
        x.XSetErrorHandler(ctypes.cast(self.handler, ctypes.c_void_p))
        GLib.io_add_watch(x.XConnectionNumber(self.dpy), GLib.PRIORITY_DEFAULT, GLib.IOCondition.IN, self.read)

    def read(self, *_):
        ev = Event()
        while self.x.XPending(self.dpy):
            self.x.XNextEvent(self.dpy, ctypes.byref(ev))
            if ev.type == CLIENT_MESSAGE and ev.client.message_type == self.protocols and ev.client.l[0] == self.ping:
                self.asked.pop(ev.client.l[2] & 0xffffffff, None)
        return True

    def takes(self, xid):
        if xid not in self.can:
            atoms, n = ctypes.POINTER(ctypes.c_ulong)(), ctypes.c_int()
            ok = self.x.XGetWMProtocols(self.dpy, xid, ctypes.byref(atoms), ctypes.byref(n))
            self.can[xid] = bool(ok) and self.ping in atoms[:n.value]
            if ok:
                self.x.XFree(atoms)
        return self.can[xid]

    def answers(self, xids):
        """asks every window once more -> the windows that are not hung"""
        if not self.dpy:
            return set(xids)
        self.read()
        now, good = time.monotonic(), set()
        for d in (self.asked, self.can):
            for gone in set(d) - set(xids):
                del d[gone]
        for xid in xids:
            if not self.takes(xid):
                good.add(xid)
                continue
            if now - self.asked.setdefault(xid, now) < HUNG:
                good.add(xid)
            ev = Event()
            c = ev.client
            c.type, c.window, c.message_type, c.format = CLIENT_MESSAGE, xid, self.protocols, 32
            c.l[0], c.l[1], c.l[2] = self.ping, int(now * 1000) & 0x7fffffff, xid
            self.x.XSendEvent(self.dpy, xid, 0, 0, ctypes.byref(ev))
        self.x.XFlush(self.dpy)
        return good
