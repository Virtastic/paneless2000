"""Small libpulse client (ctypes) on the GTK main loop: the sound server's outputs, inputs and playing streams, live.

One connection, no helper processes and no polling: the server tells us about every change (volume keys, tray slider, other
programs) and the callback runs once per burst. Volumes are percent, 0..100. Nothing here can go above 100 %: set_volume()
clamps, which is what the Pixelbook's speaker limit relies on (pixelbook/); ALSA controls are never touched.
"""
import ctypes as C

from gi.repository import GLib

NORM = 0x10000                                         # PA_VOLUME_NORM = 100 %
INVALID = 0xffffffff


class SampleSpec(C.Structure):
    _fields_ = [("format", C.c_int), ("rate", C.c_uint32), ("channels", C.c_uint8)]


class ChannelMap(C.Structure):
    _fields_ = [("channels", C.c_uint8), ("map", C.c_int * 32)]


class CVolume(C.Structure):
    _fields_ = [("channels", C.c_uint8), ("values", C.c_uint32 * 32)]


class Port(C.Structure):
    _fields_ = [("name", C.c_char_p), ("description", C.c_char_p), ("priority", C.c_uint32), ("available", C.c_int)]


class DeviceInfo(C.Structure):                         # pa_sink_info and pa_source_info have the same layout
    _fields_ = [("name", C.c_char_p), ("index", C.c_uint32), ("description", C.c_char_p), ("sample_spec", SampleSpec),
                ("channel_map", ChannelMap), ("owner_module", C.c_uint32), ("volume", CVolume), ("mute", C.c_int),
                ("monitor", C.c_uint32), ("monitor_name", C.c_char_p), ("latency", C.c_uint64), ("driver", C.c_char_p),
                ("flags", C.c_int), ("proplist", C.c_void_p), ("configured_latency", C.c_uint64), ("base_volume", C.c_uint32),
                ("state", C.c_int), ("n_volume_steps", C.c_uint32), ("card", C.c_uint32), ("n_ports", C.c_uint32),
                ("ports", C.c_void_p), ("active_port", C.POINTER(Port))]


class InputInfo(C.Structure):                          # pa_sink_input_info
    _fields_ = [("index", C.c_uint32), ("name", C.c_char_p), ("owner_module", C.c_uint32), ("client", C.c_uint32),
                ("sink", C.c_uint32), ("sample_spec", SampleSpec), ("channel_map", ChannelMap), ("volume", CVolume),
                ("buffer_usec", C.c_uint64), ("sink_usec", C.c_uint64), ("resample_method", C.c_char_p), ("driver", C.c_char_p),
                ("mute", C.c_int), ("proplist", C.c_void_p), ("corked", C.c_int), ("has_volume", C.c_int),
                ("volume_writable", C.c_int), ("format", C.c_void_p)]


class ServerInfo(C.Structure):
    _fields_ = [("user_name", C.c_char_p), ("host_name", C.c_char_p), ("server_version", C.c_char_p), ("server_name", C.c_char_p),
                ("sample_spec", SampleSpec), ("default_sink", C.c_char_p), ("default_source", C.c_char_p)]


NOTIFY = C.CFUNCTYPE(None, C.c_void_p, C.c_void_p)
SUBSCRIBE = C.CFUNCTYPE(None, C.c_void_p, C.c_int, C.c_uint32, C.c_void_p)
LIST = C.CFUNCTYPE(None, C.c_void_p, C.c_void_p, C.c_int, C.c_void_p)
SERVER = C.CFUNCTYPE(None, C.c_void_p, C.POINTER(ServerInfo), C.c_void_p)
SUCCESS = C.CFUNCTYPE(None, C.c_void_p, C.c_int, C.c_void_p)
NULL_SUCCESS = SUCCESS()
READY, FAILED, TERMINATED = 4, 5, 6


def _load():
    g = C.CDLL("libpulse-mainloop-glib.so.0")
    p = C.CDLL("libpulse.so.0")
    V, I, U, S = C.c_void_p, C.c_int, C.c_uint32, C.c_char_p
    for lib, name, res, args in (
            (g, "pa_glib_mainloop_new", V, [V]), (g, "pa_glib_mainloop_get_api", V, [V]),
            (p, "pa_proplist_new", V, []), (p, "pa_proplist_sets", I, [V, S, S]), (p, "pa_proplist_gets", S, [V, S]),
            (p, "pa_proplist_free", None, [V]),
            (p, "pa_context_new_with_proplist", V, [V, S, V]), (p, "pa_context_connect", I, [V, S, I, V]),
            (p, "pa_context_disconnect", None, [V]), (p, "pa_context_unref", None, [V]), (p, "pa_context_get_state", I, [V]),
            (p, "pa_context_set_state_callback", None, [V, NOTIFY, V]),
            (p, "pa_context_set_subscribe_callback", None, [V, SUBSCRIBE, V]),
            (p, "pa_context_subscribe", V, [V, I, SUCCESS, V]), (p, "pa_operation_unref", None, [V]),
            (p, "pa_context_get_server_info", V, [V, SERVER, V]),
            (p, "pa_context_get_sink_info_list", V, [V, LIST, V]), (p, "pa_context_get_source_info_list", V, [V, LIST, V]),
            (p, "pa_context_get_sink_input_info_list", V, [V, LIST, V]),
            (p, "pa_context_set_sink_volume_by_name", V, [V, S, C.POINTER(CVolume), SUCCESS, V]),
            (p, "pa_context_set_source_volume_by_name", V, [V, S, C.POINTER(CVolume), SUCCESS, V]),
            (p, "pa_context_set_sink_input_volume", V, [V, U, C.POINTER(CVolume), SUCCESS, V]),
            (p, "pa_context_set_sink_mute_by_name", V, [V, S, I, SUCCESS, V]),
            (p, "pa_context_set_source_mute_by_name", V, [V, S, I, SUCCESS, V]),
            (p, "pa_context_set_sink_input_mute", V, [V, U, I, SUCCESS, V]),
            (p, "pa_context_set_default_source", V, [V, S, SUCCESS, V]),
            (p, "pa_context_set_default_sink", V, [V, S, SUCCESS, V]),
            (p, "pa_channel_map_can_balance", I, [C.POINTER(ChannelMap)]),
            (p, "pa_cvolume_get_balance", C.c_float, [C.POINTER(CVolume), C.POINTER(ChannelMap)]),
            (p, "pa_cvolume_set_balance", C.POINTER(CVolume), [C.POINTER(CVolume), C.POINTER(ChannelMap), C.c_float])):
        f = getattr(lib, name)
        f.restype, f.argtypes = res, args
    return g, p


class Line:
    """One thing with a volume: kind 'sink', 'source' or 'input' (a playing stream)."""

    def __init__(self, pa, kind, i):
        self.kind, self.index = kind, i.index
        self.name = (i.name or b"").decode("utf-8", "replace")
        g = lambda k: (pa.pa_proplist_gets(i.proplist, k) or b"").decode("utf-8", "replace") if i.proplist else ""  # noqa: E731
        self.map, self.cvol = ChannelMap(), CVolume()
        C.pointer(self.map)[0], C.pointer(self.cvol)[0] = i.channel_map, i.volume
        self.mute = bool(i.mute)
        self.volume = max([i.volume.values[k] for k in range(i.volume.channels)] or [0]) * 100.0 / NORM
        self.can_balance = bool(pa.pa_channel_map_can_balance(C.byref(self.map)))
        self.balance = float(pa.pa_cvolume_get_balance(C.byref(self.cvol), C.byref(self.map))) if self.can_balance else 0.0
        self.writable = True
        if kind == "input":
            self.sink, self.corked = i.sink, bool(i.corked)
            self.app, self.binary, self.media = g(b"application.name"), g(b"application.process.binary"), g(b"media.name")
            self.writable = bool(i.has_volume and i.volume_writable)
        else:
            self.description = (i.description or b"").decode("utf-8", "replace")
            self.card = i.card
            self.port = (i.active_port[0].description or b"").decode("utf-8", "replace") if i.active_port else ""
            self.monitor = kind == "source" and i.monitor != INVALID
            self.monitor_name = (i.monitor_name or b"").decode() if self.monitor else ""


class Pulse:
    """sinks / sources / inputs: {index: Line}; default_sink / default_source: names; ready: connected and listed."""

    def __init__(self, on_change, name="Volume Control"):
        self.on_change, self.app_name = on_change, name
        self.sinks, self.sources, self.inputs = {}, {}, {}
        self.default_sink = self.default_source = ""
        self.ready, self.closed, self.ctx = False, False, None
        self._want, self._busy, self._idle, self._retry = set(), 0, 0, 500
        self.g, self.pa = _load()
        self.loop = self.g.pa_glib_mainloop_new(None)
        self.api = self.g.pa_glib_mainloop_get_api(self.loop)
        # keep every callback object alive: libpulse holds bare pointers to them
        self._cbs = {"state": NOTIFY(self._state), "event": SUBSCRIBE(self._event), "server": SERVER(self._server),
                     "sinks": LIST(lambda c, i, eol, u: self._item("sinks", i, eol)),
                     "sources": LIST(lambda c, i, eol, u: self._item("sources", i, eol)),
                     "inputs": LIST(lambda c, i, eol, u: self._item("inputs", i, eol))}
        self._new = {}
        self._connect()

    # -- connection
    def _connect(self):
        if self.closed:
            return False
        pl = self.pa.pa_proplist_new()
        for k, v in ((b"application.name", self.app_name.encode()), (b"application.icon_name", b"multimedia-volume-control")):
            self.pa.pa_proplist_sets(pl, k, v)
        self.ctx = self.pa.pa_context_new_with_proplist(self.api, None, pl)
        self.pa.pa_proplist_free(pl)
        self.pa.pa_context_set_state_callback(self.ctx, self._cbs["state"], None)
        self.pa.pa_context_set_subscribe_callback(self.ctx, self._cbs["event"], None)
        if self.pa.pa_context_connect(self.ctx, None, 1 | 2, None) < 0:       # NOAUTOSPAWN | NOFAIL (waits for the server)
            self._lost()
        return False

    def _state(self, ctx, _):
        if self.closed or ctx != self.ctx:
            return
        st = self.pa.pa_context_get_state(ctx)
        if st == READY:
            self._retry = 500
            self._op(self.pa.pa_context_subscribe(ctx, 1 | 2 | 4 | 0x80, NULL_SUCCESS, None))     # sinks, sources, streams, server
            self.refresh("server", "sinks", "sources", "inputs")
        elif st in (FAILED, TERMINATED):
            GLib.idle_add(self._lost)

    def _lost(self):
        """The sound server went away (or restarts): forget it, tell the window, try again a little later."""
        if self.closed:
            return False
        if self.ctx:
            self.pa.pa_context_unref(self.ctx)
            self.ctx = None
        self.sinks, self.sources, self.inputs, self.ready, self._busy = {}, {}, {}, False, 0
        self._want.clear()
        self._fire()
        GLib.timeout_add(self._retry, self._connect)
        self._retry = min(15000, self._retry * 2)
        return False

    def close(self):
        self.closed = True
        if self.ctx:
            self.pa.pa_context_disconnect(self.ctx)
            self.ctx = None

    # -- reading
    def _op(self, op):
        if op:
            self.pa.pa_operation_unref(op)

    def _event(self, ctx, t, index, _):
        what = {0: "sinks", 1: "sources", 2: "inputs", 7: "server"}.get(t & 0xf)
        if what:
            self.refresh(what)

    def refresh(self, *what):
        self._want.update(what)
        if not self._busy and self.ctx:
            self._next()

    def _next(self):
        want, self._want = self._want, set()
        for w in want:
            self._busy += 1
            if w == "server":
                self._op(self.pa.pa_context_get_server_info(self.ctx, self._cbs["server"], None))
            else:
                self._new[w] = {}
                f = {"sinks": self.pa.pa_context_get_sink_info_list, "sources": self.pa.pa_context_get_source_info_list,
                     "inputs": self.pa.pa_context_get_sink_input_info_list}[w]
                self._op(f(self.ctx, self._cbs[w], None))

    def _server(self, ctx, info, _):
        if info:
            self.default_sink = (info[0].default_sink or b"").decode()
            self.default_source = (info[0].default_source or b"").decode()
        self._done()

    def _item(self, what, info, eol):
        if eol or not info:
            setattr(self, what, self._new.pop(what, {}))
            self._done()
            return
        typ, kind = (InputInfo, "input") if what == "inputs" else (DeviceInfo, what[:-1])
        ln = Line(self.pa, kind, C.cast(info, C.POINTER(typ))[0])
        self._new[what][ln.index] = ln

    def _done(self):
        self._busy = max(0, self._busy - 1)
        if self._busy:
            return
        if self._want:
            self._next()
            return
        self.ready = True
        self._fire()

    def _fire(self):
        if not self._idle:
            self._idle = GLib.idle_add(self._run)

    def _run(self):
        self._idle = 0
        if not self.closed:
            self.on_change()
        return False

    # -- writing
    def set_volume(self, ln, volume, balance=0.0):
        """Percent 0..100 (never more) and balance -1..1."""
        if not self.ctx or not ln.writable:
            return
        v = CVolume()
        v.channels = ln.cvol.channels
        n = int(round(max(0.0, min(100.0, volume)) * NORM / 100.0))
        for k in range(v.channels):
            v.values[k] = n
        if ln.can_balance and balance:
            self.pa.pa_cvolume_set_balance(C.byref(v), C.byref(ln.map), max(-1.0, min(1.0, balance)))
        for k in range(v.channels):
            v.values[k] = min(NORM, v.values[k])
        if ln.kind == "input":
            op = self.pa.pa_context_set_sink_input_volume(self.ctx, ln.index, C.byref(v), NULL_SUCCESS, None)
        else:
            f = self.pa.pa_context_set_sink_volume_by_name if ln.kind == "sink" else self.pa.pa_context_set_source_volume_by_name
            op = f(self.ctx, ln.name.encode(), C.byref(v), NULL_SUCCESS, None)
        self._op(op)

    def set_mute(self, ln, on):
        if not self.ctx:
            return
        if ln.kind == "input":
            op = self.pa.pa_context_set_sink_input_mute(self.ctx, ln.index, int(on), NULL_SUCCESS, None)
        else:
            f = self.pa.pa_context_set_sink_mute_by_name if ln.kind == "sink" else self.pa.pa_context_set_source_mute_by_name
            op = f(self.ctx, ln.name.encode(), int(on), NULL_SUCCESS, None)
        self._op(op)

    def set_default(self, ln):
        if self.ctx:
            f = self.pa.pa_context_set_default_sink if ln.kind == "sink" else self.pa.pa_context_set_default_source
            self._op(f(self.ctx, ln.name.encode(), NULL_SUCCESS, None))
