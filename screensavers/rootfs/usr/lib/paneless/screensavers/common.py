"""Shared runner for the PANELESS Windows 2000 screensavers.

Command line (Windows .scr conventions plus xscreensaver/xfce4-screensaver conventions):
  /s  -s  --fullscreen          run full screen; any key, click or mouse movement ends it
  /c  /c:N  -c  --config        open the "<Name> Setup" settings dialog
  /p N  /p:N  --preview N       draw a small live preview inside X window N (Display tab monitor)
  -window-id N  --window-id N   draw inside X window N (xscreensaver style)
  XSCREENSAVER_WINDOW=N         (environment, set by xfce4-screensaver) same as -window-id
  -root  --root                 draw on the root window
  --window WxH                  ordinary test window
  --snapshot FILE --frames N    render N frames, save the last one as PNG and exit (QA)
  --seed N                      deterministic random sequence (QA)
Settings: ~/.config/paneless/screensavers/<id>.ini  ([Settings] key = value)
"""
import configparser
import os
import random
import signal
import sys
import time

LIB = os.path.dirname(os.path.abspath(__file__))
DATA = os.environ.get("PANELESS_SSAVER_DATA", "/usr/share/paneless/screensavers")


def cfg_path(sid):
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(base, "paneless", "screensavers", sid + ".ini")


def step10(v, hi=100):
    """A slider value of the original's Setup (0 to hi) as 1..10."""
    return 1 + 9.0 * max(0, min(hi, v)) / hi


def load_cfg(sid, defaults):
    cp = configparser.ConfigParser(interpolation=None)
    cp.optionxform = str
    cp.read(cfg_path(sid))
    out = dict(defaults)
    if cp.has_section("Settings"):
        for k, v in cp.items("Settings"):
            if k in defaults:
                d = defaults[k]
                try:
                    if isinstance(d, bool):
                        out[k] = v.strip().lower() in ("1", "true", "yes", "on")
                    elif isinstance(d, int):
                        out[k] = int(v)
                    elif isinstance(d, float):
                        out[k] = float(v)
                    elif isinstance(d, tuple):
                        out[k] = tuple(int(x) for x in v.replace(",", " ").split())
                    else:
                        out[k] = v
                except ValueError:
                    pass
    return out


def save_cfg(sid, values):
    p = cfg_path(sid)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    cp = configparser.ConfigParser(interpolation=None)
    cp.optionxform = str
    cp["Settings"] = {}
    for k, v in values.items():
        if isinstance(v, tuple):
            v = " ".join(str(x) for x in v)
        elif isinstance(v, bool):
            v = "1" if v else "0"
        cp["Settings"][k] = str(v)
    tmp = p + ".tmp"
    with open(tmp, "w") as fh:
        cp.write(fh)
    os.replace(tmp, p)


def parse_wid(s):
    s = s.strip()
    return int(s, 16) if s.lower().startswith("0x") else int(s)


def parse_args(argv):
    a = {"mode": None, "wid": 0, "preview": False, "config": False, "size": (800, 600),
         "snapshot": None, "frames": 90, "seed": None}
    it = iter(range(len(argv)))
    k = 0
    while k < len(argv):
        arg = argv[k]
        low = arg.lower()
        nxt = argv[k + 1] if k + 1 < len(argv) else None
        if low in ("/s", "-s", "--fullscreen"):
            a["mode"] = "fullscreen"
        elif low.startswith("/c") or low in ("-c", "--config", "-config", "--settings"):
            a["config"] = True
        elif low.startswith("/p:") or low.startswith("/p") and len(low) > 2:
            a["mode"], a["wid"], a["preview"] = "embed", parse_wid(arg[3:] if ":" in arg else arg[2:]), True
        elif low in ("/p", "--preview", "-preview"):
            a["mode"], a["wid"], a["preview"] = "embed", parse_wid(nxt), True
            k += 1
        elif low in ("-window-id", "--window-id"):
            a["mode"], a["wid"] = "embed", parse_wid(nxt)
            k += 1
        elif low in ("-root", "--root"):
            a["mode"] = a["mode"] or "root"
        elif low == "--window":
            w, h = nxt.lower().split("x")
            a["mode"], a["size"] = "window", (int(w), int(h))
            k += 1
        elif low == "--snapshot":
            a["snapshot"] = nxt
            k += 1
        elif low == "--frames":
            a["frames"] = int(nxt)
            k += 1
        elif low == "--seed":
            a["seed"] = int(nxt)
            k += 1
        k += 1
    env = os.environ.get("XSCREENSAVER_WINDOW")
    if not a["config"] and env and a["mode"] in (None, "root"):
        a["mode"], a["wid"] = "embed", parse_wid(env)
    if a["mode"] is None:
        a["mode"] = "fullscreen"
    return a


class Saver:
    """Base class. Subclasses set ID, NAME, DEFAULTS, FPS, STENCIL and implement setup()/frame()."""
    ID = "base"
    NAME = "Base"
    DEFAULTS = {}
    FPS = 30
    STENCIL = False

    def __init__(self, cfg, preview=False):
        self.cfg = cfg
        self.preview = preview
        self.w = self.h = 1
        self.dirty = True

    def resize(self, w, h):
        self.w, self.h = w, h
        self.setup()

    def setup(self):
        pass

    def frame(self, t, dt):
        """Draw one frame. Return True if something was drawn (buffers get swapped)."""
        return True


def save_png(path, w, h):
    import ctypes as C
    import cairo
    from xgl import gl, GL_BGRA, GL_UNSIGNED_BYTE, GL_PACK_ALIGNMENT
    stride = w * 4
    buf = (C.c_ubyte * (stride * h))()
    gl.glPixelStorei(GL_PACK_ALIGNMENT, 4)
    gl.glReadPixels(0, 0, w, h, GL_BGRA, GL_UNSIGNED_BYTE, buf)
    raw = bytes(buf)
    flipped = bytearray(stride * h)
    for y in range(h):
        flipped[y * stride:(y + 1) * stride] = raw[(h - 1 - y) * stride:(h - y) * stride]
    for p in range(3, len(flipped), 4):
        flipped[p] = 255
    surf = cairo.ImageSurface.create_for_data(flipped, cairo.FORMAT_ARGB32, w, h, stride)
    surf.write_to_png(path)


def run(cls, argv=None):
    argv = sys.argv[1:] if argv is None else argv
    a = parse_args(argv)
    if a["config"]:
        import settings
        sys.exit(settings.run_dialog(cls))
    if a["seed"] is not None:
        random.seed(a["seed"])
    cfg = load_cfg(cls.ID, cls.DEFAULTS)
    from xgl import Surface, XRootWindow, XOpenDisplay
    mode, wid = a["mode"], a["wid"]
    if mode == "root":
        import xgl
        d = xgl.XOpenDisplay(None)
        wid = xgl.XRootWindow(d, xgl.XDefaultScreen(d))
        mode = "embed"
    surf = Surface(mode, wid, a["size"], stencil=cls.STENCIL, title=cls.NAME)
    # a small embedding window (Display tab monitor, ~152x112) is a preview even without --preview
    preview = a["preview"] or (mode in ("embed", "window") and surf.h < 300 and surf.w < 400)
    a["preview"] = preview
    saver = cls(cfg, preview=preview)
    running = [True]

    def stop(*_):
        running[0] = False
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGHUP, stop)
    fps = min(cls.FPS, 20) if a["preview"] else cls.FPS
    period = 1.0 / fps
    t0 = time.monotonic()
    last = t0
    n = 0
    try:
        while running[0]:
            if not surf.poll():
                break
            if surf.resized:
                surf.resized = False
                if not n or (surf.w, surf.h) != (saver.w, saver.h):     # not when a covered window is only uncovered
                    saver.resize(surf.w, surf.h)
                saver.dirty = True
            now = time.monotonic()
            if a["snapshot"]:
                now = t0 + n * period          # fixed timestep for reproducible captures
            drew = saver.frame(now - t0, min(0.25, now - last) if n else period)
            last = now
            n += 1
            if a["snapshot"] and n >= a["frames"]:
                if not drew:
                    saver.dirty = True
                    saver.frame(now - t0, 0.0)
                save_png(a["snapshot"], surf.w, surf.h)   # reads the back buffer before the swap
                break
            if drew:
                surf.swap()
            if not a["snapshot"]:
                sl = period - (time.monotonic() - now)
                if sl > 0:
                    time.sleep(sl)
    finally:
        surf.close()


def main_for(module_name):
    import importlib
    mod = importlib.import_module(module_name)
    run(mod.SAVER)
