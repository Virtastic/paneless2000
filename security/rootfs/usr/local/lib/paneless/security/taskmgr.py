#!/usr/bin/python3
"""Windows 2000 Task Manager for PANELESS (Xubuntu 26.04, XFCE 4.20, marco).

Geometry is measured from lossless Win2K Professional captures (guidebookgallery.org,
taskmgr Applications / Processes / Performance, 404x447 window = 396x420 client).
Real data underneath:
  Applications  top-level windows via libwnck 3 (gir1.2-wnck-3.0): Switch To, End Task
                (WM_DELETE_WINDOW, then "End Program" -> SIGKILL), New Task...
  Processes     /proc: Image Name (as Windows 2000 names it: procnames.py), PID, CPU, CPU Time, Mem Usage and the
                columns of COLUMNS (Select Columns...), End Process (SIGKILL, as TerminateProcess), End Process Tree,
                Set Priority (nice), Set Affinity... (sched_setaffinity)
  Performance   /proc/stat, /proc/meminfo, /proc/loadavg, /proc/sys/fs/file-nr
Status bar: Processes / CPU Usage / Mem Usage (commit charge / commit limit).
"""
import os
import signal
import warnings
import shutil
import subprocess
import sys
import time
import types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(1, "/usr/local/lib/paneless/admintools")
import ping  # noqa: E402
import procnames  # noqa: E402
import w2k  # noqa: E402
from w2k import Gdk, GdkPixbuf, GLib, Gtk, Pango  # noqa: E402
from gi.repository import GObject  # noqa: E402
import paneless_a11y as a11y  # noqa: E402
import cairo  # noqa: E402

try:
    import psutil
except ImportError:          # python3-psutil is in Xubuntu's standard seed; /proc fallback below
    psutil = None

try:
    import gi
    gi.require_version("Wnck", "3.0")
    from gi.repository import Wnck
except (ValueError, ImportError):
    Wnck = None

warnings.filterwarnings("ignore", category=DeprecationWarning)
APP_ID = "org.paneless.TaskManager"
CONF = os.path.join(GLib.get_user_config_dir(), "paneless", "taskmgr.conf")

GREEN = w2k.rgb(0, 255, 0)
DIMGREEN = w2k.rgb(0, 128, 0)
GRID = w2k.rgb(0, 128, 64)
YELLOW = w2k.rgb(255, 255, 0)
RED = w2k.rgb(255, 0, 0)

# Select Columns (dialog 121 of taskmgr.exe) in the order Task Manager lists them:
# key, check box, header, width, right-aligned. No check box id in here = Linux keeps no such number: greyed there.
COLUMNS = [("name", 1061, "Image Name", 107, 0), ("pid", 1062, "PID", 50, 1), ("user", 1088, "Username", 90, 0),
           ("session", 1087, "Session ID", 60, 1), ("cpu", 1063, "CPU", 35, 1), ("time", 1064, "CPU Time", 70, 1),
           ("mem", 1065, "Mem Usage", 70, 1), ("peak", 1075, "Peak Mem Usage", 95, 1), ("memd", 1066, "Mem Delta", 70, 1),
           ("pf", 1067, "Page Faults", 70, 1), ("pfd", 1068, "PF Delta", 60, 1), ("vm", 1069, "VM Size", 70, 1),
           ("prio", 1072, "Base Pri", 60, 0), ("handles", 1073, "Handles", 55, 1), ("threads", 1074, "Threads", 55, 1),
           ("ior", 2032, "I/O Reads", 65, 1), ("iow", 2033, "I/O Writes", 65, 1),
           ("iorb", 2035, "I/O Read Bytes", 90, 1), ("iowb", 2036, "I/O Write Bytes", 90, 1)]
BASIC = ("name", "pid", "cpu", "time", "mem")
EXTRA = [c[0] for c in COLUMNS if c[0] not in BASIC]       # store columns 9.. : a text and a number for each
NOSOURCE = (1070, 1071, 1084, 1085, 2034, 2037)            # Paged/Non-paged Pool, USER/GDI Objects, I/O Other

SPEEDS = {"high": 500, "normal": 1000, "low": 4000, "paused": 0}
HIST = 600                     # samples kept

# The digits of the meters: the picture taskmgr.exe itself draws them from (bitmap 102, 96x11: twelve cells of 8 px, 0-9, % and K),
# one number per row, leftmost pixel = highest bit
_LED = [int(r, 16) for r in (
    "fe04fefe82fefefefefe0000", "820402028280800282826488", "820402028280800282829890", "8204020282808002828268a0",
    "8204020282808002828210e0", "8204fe3efefefe02fefe1090", "820480020202820282022090", "820480020202820282022c88",
    "820480020202820282025288", "820480020202820282024c84", "fe04fefe02fefe02fefe0000")]
_CELL = {c: i for i, c in enumerate("0123456789%K")}


def draw_led(cr, x, y, w, s, color=GREEN):
    """Right-aligned in a centred field, as measured in the real window: 4 cells + 4 px for the CPU, 7 cells for the memory."""
    n = len(s)
    if s[-1] == "%":
        left = x + (w - 36) // 2 + 8 * (4 - n)
    else:
        left = x + max(0, (w - 8 * max(n, 7)) // 2) + 8 * max(0, 7 - n)
    cr.set_source_rgb(*color)
    for i, ch in enumerate(s):
        cx = left + 8 * i
        if ch == "K" and cx + 6 > x + w:      # 10 GB and more: Windows never had to fit this many digits
            cx -= 1
        for j, bits in enumerate(_LED):
            row = bits >> (8 * (11 - _CELL[ch])) & 0xff
            for k in range(8):
                if row >> (7 - k) & 1:
                    cr.rectangle(cx + k, y + j, 1, 1)
    cr.fill()


def fmt_k(n):
    return f"{int(n):,} K"


def fmt_cputime(sec):
    sec = int(sec)
    return f"{sec // 3600}:{(sec // 60) % 60:02d}:{sec % 60:02d}"


# ====================================================================== data
def meminfo():
    m = {}
    try:
        with open("/proc/meminfo") as f:
            for line in f:
                k, v = line.split(":", 1)
                m[k] = int(v.split()[0])
    except OSError:
        pass
    return m


class Stats:
    """System-wide numbers, refreshed every tick."""

    def __init__(self):
        self.prev = self._cpu_times()
        self.cpu = 0.0
        self.kernel = 0.0
        self.percpu = []
        self.percpu_k = []
        self.cpu_hist = []
        self.kern_hist = []
        self.percpu_hist = []
        self.mem_hist = []
        self.peak = 0
        self.mem = {}
        self.update_mem()

    @staticmethod
    def _cpu_times():
        rows = []
        try:
            with open("/proc/stat") as f:
                for line in f:
                    if not line.startswith("cpu"):
                        break
                    p = line.split()
                    v = [int(x) for x in p[1:9]]
                    user, nice, system, idle, iowait, irq, softirq, steal = (v + [0] * 8)[:8]
                    busy = user + nice + system + irq + softirq + steal
                    kern = system + irq + softirq
                    rows.append((busy, kern, busy + idle + iowait))
        except OSError:
            rows = [(0, 0, 1)]
        return rows

    def update(self):
        now = self._cpu_times()
        res = []
        for (b0, k0, t0), (b1, k1, t1) in zip(self.prev, now):
            dt = max(1, t1 - t0)
            res.append((100.0 * (b1 - b0) / dt, 100.0 * (k1 - k0) / dt))
        self.prev = now
        if res:
            self.cpu, self.kernel = res[0]
            self.percpu = [r[0] for r in res[1:]]
            self.percpu_k = [r[1] for r in res[1:]]
        self.cpu_hist = (self.cpu_hist + [self.cpu])[-HIST:]
        self.kern_hist = (self.kern_hist + [self.kernel])[-HIST:]
        if len(self.percpu_hist) != len(self.percpu):
            self.percpu_hist = [[] for _ in self.percpu]
        for i, v in enumerate(self.percpu):
            self.percpu_hist[i] = (self.percpu_hist[i] + [(v, self.percpu_k[i])])[-HIST:]
        self.update_mem()
        self.mem_hist = (self.mem_hist + [self.commit / max(1, self.limit) * 100])[-HIST:]

    def update_mem(self):
        m = meminfo()
        self.mem = m
        total = m.get("MemTotal", 0)
        avail = m.get("MemAvailable", m.get("MemFree", 0))
        swap_used = m.get("SwapTotal", 0) - m.get("SwapFree", 0)
        self.phys_total = total
        self.phys_avail = avail
        self.cache = m.get("Cached", 0) + m.get("Buffers", 0)
        self.commit = total - avail + swap_used
        self.limit = total + m.get("SwapTotal", 0)
        self.peak = max(self.peak, self.commit)
        self.k_paged = m.get("SReclaimable", 0)
        self.k_nonpaged = m.get("SUnreclaim", 0) + m.get("KernelStack", 0) + m.get("PageTables", 0)
        self.k_total = self.k_paged + self.k_nonpaged

    @staticmethod
    def handles():
        try:
            with open("/proc/sys/fs/file-nr") as f:
                return int(f.read().split()[0])
        except (OSError, ValueError, IndexError):
            return 0

    @staticmethod
    def threads():
        try:
            with open("/proc/loadavg") as f:
                return int(f.read().split()[3].split("/")[1])
        except (OSError, ValueError, IndexError):
            return 0


class ProcTable:
    """Per-process rows: (pid, name, cpu%, cputime, rss_k)."""

    def __init__(self):
        self.procs = {}
        self.ncpu = os.cpu_count() or 1
        self.clk = os.sysconf("SC_CLK_TCK")
        self.prev = {}
        self.prev_t = time.monotonic()
        self.stat = {}              # pid: the fields of /proc/PID/stat, for the chosen extra columns
        self.last = {}              # pid: (memory, page faults) of the round before
        self.users = {}

    def user(self, uid):
        if uid not in self.users:
            import pwd
            try:
                self.users[uid] = "SYSTEM" if uid == 0 else pwd.getpwuid(uid).pw_name.rpartition("\\")[2]
            except KeyError:
                self.users[uid] = str(uid)
        return self.users[uid]

    def extras(self, rows, want):
        """{pid: {key: (text, number)}} for the extra columns in `want`; what belongs to another user and is kept
        from us (handles, I/O) says N/A"""
        out, last = {}, {}
        na = ("N/A", -1)
        for pid, _n, _c, _t, rss in rows:
            st = self.stat.get(pid)
            d = out[pid] = {}
            if st is None:                          # System Idle Process and System
                for k in want:
                    d[k] = {"user": ("SYSTEM", 0), "session": ("0", 0), "threads": (str(self.ncpu), self.ncpu) if pid == 0 else na,
                            "prio": ("N/A", 0) if pid == 0 else ("Normal", 8)}.get(k, ("0", 0) if k in ("memd", "pfd") else na)
                continue
            faults = int(st[7]) + int(st[9])
            was = self.last.get(pid, (rss, faults))
            last[pid] = (rss, faults)
            text = {}
            if {"peak", "vm"} & want:
                try:
                    with open(f"/proc/{pid}/status") as f:
                        text = dict(x.split(":", 1) for x in f.read().splitlines() if ":" in x)
                except OSError:
                    pass
            io = {}
            if {"ior", "iow", "iorb", "iowb"} & want:
                try:
                    with open(f"/proc/{pid}/io") as f:
                        io = dict(x.split(":", 1) for x in f.read().splitlines() if ":" in x)
                except OSError:
                    pass

            def kb(*keys):
                try:
                    v = sum(int(text[k].split()[0]) for k in keys)
                    return fmt_k(v), v
                except (KeyError, ValueError, IndexError):
                    return na

            def num(v):
                return f"{v:,}", v
            for k in want:
                try:
                    if k == "user":
                        uid = os.stat(f"/proc/{pid}").st_uid
                        d[k] = (self.user(uid), uid)
                    elif k == "session":
                        with open(f"/proc/{pid}/sessionid") as f:
                            v = int(f.read() or 0)
                        d[k] = ("0", 0) if v == 0xffffffff else (str(v), v)
                    elif k == "peak":
                        d[k] = kb("VmHWM")
                    elif k == "vm":                 # the memory only this process has, in the RAM or paged out
                        d[k] = kb("RssAnon", "VmSwap")
                    elif k == "memd":
                        d[k] = (fmt_k(rss - was[0]), rss - was[0])
                    elif k == "pf":
                        d[k] = num(faults)
                    elif k == "pfd":
                        d[k] = num(faults - was[1])
                    elif k == "prio":
                        rt = int(st[37]) if st[38] in ("1", "2") else 0
                        nice = int(st[16])
                        d[k] = next((t, n) for top, t, n in ((-20, "Realtime", 24), (-10, "High", 13), (-1, "Above Normal", 10),
                                                             (0, "Normal", 8), (9, "Below Normal", 6), (99, "Low", 4))
                                    if nice <= top or (rt and n == 24))
                    elif k == "handles":
                        d[k] = num(len(os.listdir(f"/proc/{pid}/fd")))
                    elif k == "threads":
                        d[k] = num(int(st[17]))
                    else:
                        d[k] = num(int(io[{"ior": "syscr", "iow": "syscw", "iorb": "rchar", "iowb": "wchar"}[k]]))
                except (OSError, KeyError, ValueError, IndexError):
                    d[k] = na
        self.last = last
        return out

    def rows(self, idle_pct):
        out = []
        now = time.monotonic()
        dt = max(1e-3, now - self.prev_t)
        cur = {}
        self.stat = {}
        ksum = [0.0, 0.0]
        for name in os.listdir("/proc"):
            if not name.isdigit():
                continue
            pid = int(name)
            try:
                with open(f"/proc/{pid}/stat") as f:
                    st = f.read()
                comm = st[st.index("(") + 1:st.rindex(")")]
                rest = st[st.rindex(")") + 2:].split()
                ticks = int(rest[11]) + int(rest[12])
                rss = int(rest[21]) * (os.sysconf("SC_PAGE_SIZE") // 1024)
            except (OSError, ValueError, IndexError):
                continue
            if rest[0] == "Z":
                continue
            cur[pid] = ticks
            pt = self.prev.get(pid)
            cpu = 0.0 if pt is None else (ticks - pt) / self.clk / dt / self.ncpu * 100
            kthread = (int(rest[6]) & 0x00200000) or pid == 2
            if kthread:     # kernel threads are shown as one "System" process (Win2K: System)
                ksum[0] += cpu
                ksum[1] += ticks / self.clk
                continue
            self.stat[pid] = rest
            out.append((pid, procnames.image(pid, comm), cpu, ticks / self.clk, rss))
        self.prev, self.prev_t = cur, now
        idle_time = 0
        try:
            with open("/proc/stat") as f:
                p = f.readline().split()
                idle_time = (int(p[4]) + int(p[5])) / self.clk / self.ncpu
        except (OSError, ValueError, IndexError):
            pass
        out.insert(0, (2, "System", ksum[0], ksum[1], 212))
        out.insert(0, (0, "System Idle Process", idle_pct, idle_time, 16))
        return out


def cpu_str(v):
    return f"{min(99, int(round(v))):02d}"


# ====================================================================== widgets
class StatusBar(Gtk.DrawingArea):
    """Win2K status bar: three sunken panes + size grip, 20 px tall."""

    def __init__(self):
        super().__init__()
        a11y.text(self, lambda: ', '.join(t for t in self.texts if t))
        self.set_size_request(-1, 20)
        self.texts = ["", "", ""]
        self.connect("draw", self._draw)

    def set(self, a, b, c):
        if [a, b, c] != self.texts:
            self.texts = [a, b, c]
            # Mem Usage pane: Win2K's 396 px client fits ~169 px of text ("8000000K / 9000000K").
            # Hosts with more RAM need a wider pane: grow the window's minimum width instead of
            # truncating (only ever grows, so the text never jumps back and forth).
            tw = w2k.text_size(self, c)[0]
            need = 218 + tw + 6 + 2
            if need > self.get_size_request()[0] and need > 396:
                self.set_size_request(need, 20)
            self.queue_draw()

    def _draw(self, w, cr):
        W = self.get_allocated_width()
        w2k.fill(cr, 0, 0, W, 20, w2k.FACE)
        panes = [(0, 96), (98, 118), (218, max(40, W - 218))]
        for (x, pw), t in zip(panes, self.texts):
            w2k.thin_sunken(cr, x, 2, pw, 18)
            cr.save()
            cr.rectangle(x + 1, 3, pw - 2, 16)
            cr.clip()
            w2k.text(cr, w, x + 2, 4, t)
            cr.restore()
        # size grip
        w2k.fill(cr, W - 13, 7, 13, 13, w2k.FACE)      # the grip covers the pane's corner
        # three ridges, drawn point by point (a slanted line of cairo's is soft)
        for k in range(3):
            for j, c in enumerate((w2k.WHITE, w2k.SHADOW, w2k.SHADOW)):
                d = 12 - 4 * k - j
                cr.set_source_rgb(*c)
                for t in range(d):
                    cr.rectangle(W - 2 - t, 18 - (d - 1 - t), 1, 1)
                cr.fill()
        return True


class Etched(Gtk.DrawingArea):
    """The 2 px etched line under the menu bar."""

    def __init__(self):
        super().__init__()
        a11y.decor(self)
        self.set_size_request(-1, 2)
        self.connect("draw", self._draw)

    def _draw(self, w, cr):
        W = self.get_allocated_width()
        w2k.hline(cr, 0, 0, W, w2k.SHADOW)
        w2k.hline(cr, 0, 1, W, w2k.WHITE)
        return True


class PerfPage(Gtk.DrawingArea):
    """The Performance tab, drawn 1:1 (base layout 382x347 inside the tab page)."""

    BW, BH = 382, 347

    def __init__(self, app):
        super().__init__()
        a11y.live(self, lambda: ('panel', 'Performance, CPU Usage %d%%, MEM Usage %dK' % (round(self.app.stats.cpu), self.app.stats.commit), ''))
        self.app = app
        self.connect("draw", self._draw)
        self.scroll = 0

    def _draw(self, w, cr):
        W, H = self.get_allocated_width(), self.get_allocated_height()
        w2k.fill(cr, 0, 0, W, H, w2k.FACE)
        dx, dy = max(0, W - self.BW), max(0, H - self.BH)
        hy = dy // 2                      # extra height split between the two graph rows
        s = self.app.stats
        o = -4                            # page content origin vs. the measured page frame
        X = lambda v: v + o               # noqa: E731
        # --- CPU row
        gh1 = 84 + hy
        w2k.groupbox(cr, w, X(16), X(10), 90, gh1 + 6, "CPU Usage")
        w2k.groupbox(cr, w, X(121), X(10), 249 + dx, gh1 + 6, "CPU Usage History")
        self.meter(cr, X(24), X(30), 72, 62 + hy, s.cpu, f"{int(round(s.cpu))}%",
                   kernel=s.kernel if self.app.opt["kernel"] else None)
        self.graph_cpu(cr, X(129), X(30), 233 + dx, 62 + hy)
        # --- MEM row
        y2 = 110 + hy
        w2k.groupbox(cr, w, X(16), X(y2 - 6), 90, gh1 + 6, "MEM Usage")
        w2k.groupbox(cr, w, X(121), X(y2 - 6), 249 + dx, gh1 + 6, "Memory Usage History")
        self.meter(cr, X(25), X(y2 + 14), 72, 62 + hy, s.commit / max(1, s.limit) * 100,
                   f"{s.commit}K", mem=True)
        self.graph(cr, X(129), X(y2 + 14), 233 + dx, 62 + hy, [s.mem_hist], [YELLOW])
        # --- totals
        y3 = 207 + dy
        hw = dx // 2
        self.box(cr, w, X(16), X(y3), 170 + hw, "Totals",
                 [("Handles", s.handles()), ("Threads", s.threads()), ("Processes", self.app.nproc)], True)
        self.box(cr, w, X(199 + hw), X(y3), 171 + dx - hw, "Physical Memory (K)",
                 [("Total", s.phys_total), ("Available", s.phys_avail), ("System Cache", s.cache)], True)
        self.box(cr, w, X(16), X(y3 + 71), 170 + hw, "Commit Charge (K)",
                 [("Total", s.commit), ("Limit", s.limit), ("Peak", s.peak)])
        self.box(cr, w, X(199 + hw), X(y3 + 71), 171 + dx - hw, "Kernel Memory (K)",
                 [("Total", s.k_total), ("Paged", s.k_paged), ("Nonpaged", s.k_nonpaged)])
        return True

    def box(self, cr, w, x, y, bw, title, rows, upper=False):
        w2k.groupbox(cr, w, x, y - 6, bw, 63, title)
        for i, (k, v) in enumerate(rows):
            ty = y + 10 + i * 15 - (i == 2 and upper)               # measured: the last row of the two upper boxes stands 1 px higher
            w2k.text(cr, w, x + 9, ty, k)
            sv = str(int(v))
            tw, _ = w2k.text_size(w, sv)
            w2k.text(cr, w, x + bw - 12 - tw + 1, ty, sv)

    def meter(self, cr, x, y, mw, mh, pct, label, kernel=None, mem=False):
        w2k.sunken(cr, x, y, mw, mh)
        ix, iy, iw, ih = x + 2, y + 2, mw - 4, mh - 4
        w2k.fill(cr, ix, iy, iw, ih, w2k.BLACK)
        bx = ix + 17
        top, bottom = iy + 6, iy + ih - 25          # bars area (rows of 3 px)
        nseg = max(1, (bottom - top) // 3)
        lit = int(pct / 100 * nseg + 0.5)
        if pct > 0 and lit == 0:
            lit = 1
        klit = int((kernel or 0) / 100 * nseg + 0.5) if kernel is not None else 0
        for i in range(nseg):
            yy = bottom - (i + 1) * 3
            if i < lit:
                cr.set_source_rgb(*(RED if i < klit else GREEN))
                cr.rectangle(bx, yy, 16, 2)
                cr.rectangle(bx + 17, yy, 16, 2)
                cr.fill()
            else:
                cr.set_source_rgb(*DIMGREEN)
                for col in (bx, bx + 17):
                    for k in range(0, 16, 2):
                        cr.rectangle(col + k, yy, 1, 1)
                        cr.rectangle(col + k + 1, yy + 1, 1, 1)
                cr.fill()
        cr.save()
        cr.rectangle(ix, iy, iw, ih)
        cr.clip()
        draw_led(cr, ix, iy + ih - 17, iw, label)
        cr.restore()

    def _grid(self, cr, ix, iy, iw, ih):
        cr.set_source_rgb(*GRID)
        off = self.scroll % 12
        x = ix + iw - 2 - off
        while x >= ix:
            cr.rectangle(x, iy, 1, ih)
            x -= 12
        y = iy + ih - 1 - 10
        y = iy + 11
        while y < iy + ih:
            cr.rectangle(ix, y, iw, 1)
            y += 12
        cr.fill()

    def graph(self, cr, x, y, gw, gh, series, colors, step=2):
        w2k.sunken(cr, x, y, gw, gh)
        ix, iy, iw, ih = x + 2, y + 2, gw - 4, gh - 4
        w2k.fill(cr, ix, iy, iw, ih, w2k.BLACK)
        self._grid(cr, ix, iy, iw, ih)
        cr.save()
        cr.rectangle(ix, iy, iw, ih)
        cr.clip()
        cr.set_line_width(1)
        cr.set_antialias(cairo.ANTIALIAS_NONE)
        for data, col in zip(series, colors):
            if not data:
                continue
            cr.set_source_rgb(*col)
            n = min(len(data), iw // step + 2)
            pts = data[-n:]
            for i, v in enumerate(pts):
                px = ix + iw - 1 - (n - 1 - i) * step
                py = iy + ih - 1 - round(min(100, max(0, v)) / 100 * (ih - 1))
                if i == 0:
                    cr.move_to(px + 0.5, py + 0.5)
                else:
                    cr.line_to(px + 0.5, py + 0.5)
            cr.stroke()
        cr.restore()

    def graph_cpu(self, cr, x, y, gw, gh):
        s = self.app.stats
        kern = self.app.opt["kernel"]
        if self.app.opt["percpu"] and len(s.percpu_hist) > 1:
            n = len(s.percpu_hist)
            gap = 3
            each = max(10, (gw - gap * (n - 1)) // n)
            for i, h in enumerate(s.percpu_hist):
                series, cols = [[a for a, _ in h]], [GREEN]
                if kern:
                    series.append([b for _, b in h])
                    cols.append(RED)
                self.graph(cr, x + i * (each + gap), y, each, gh, series, cols)
        else:
            series, cols = [s.cpu_hist], [GREEN]
            if kern:
                series.append(s.kern_hist)
                cols.append(RED)
            self.graph(cr, x, y, gw, gh, series, cols)


# ====================================================================== main window
class TaskManager(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Windows Task Manager")
        w2k.install_css()
        self.get_style_context().add_class("paneless-sec")
        self.app = app
        pb16, pb32 = w2k.pixbuf("taskmgr", 16), w2k.pixbuf("taskmgr", 32)
        if pb16 is not None:
            self.set_icon_list([p for p in (pb16, pb32) if p is not None])
        else:
            self.set_icon_name("utilities-system-monitor")
        self.opt = {"ontop": True, "minuse": True, "hidemin": True, "speed": "normal",
                    "percpu": False, "kernel": False, "tab": 0, "view": "details",
                    "columns": ",".join(BASIC)}
        self.load_conf()
        self.set_default_size(396, 420)
        self.set_size_request(300, 280)
        self.stats = Stats()
        self.ptable = ProcTable()
        self.nproc = 0
        self.timer = None
        self.cpu_icon = None

        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.add(v)
        self.menubar = Gtk.MenuBar()
        v.pack_start(self.menubar, False, False, 0)
        v.pack_start(Etched(), False, False, 0)

        self.nb = Gtk.Notebook()
        self.nb.set_margin_start(5)
        self.nb.set_margin_end(5)
        self.nb.set_margin_top(3)
        self.nb.set_margin_bottom(5)
        self.nb.set_scrollable(False)
        v.pack_start(self.nb, True, True, 0)
        self.status = StatusBar()
        v.pack_end(self.status, False, False, 0)

        self.nb.append_page(self.build_apps(), Gtk.Label.new_with_mnemonic("Applications"))
        self.nb.append_page(self.build_procs(), Gtk.Label.new_with_mnemonic("Processes"))
        self.perf = PerfPage(self)
        self.nb.append_page(self.perf, Gtk.Label.new_with_mnemonic("Performance"))
        self.nb.connect("switch-page", lambda nb, p, i: GLib.idle_add(self.on_tab, i))

        self.set_keep_above(self.opt["ontop"])
        self.connect("window-state-event", self.on_state)
        self.connect("delete-event", self.on_delete)
        self.connect("key-press-event", self.on_key)
        self.show_all()
        self.set_view(self.opt["view"])
        self.nb.set_current_page(self.opt.get("tab", 0))
        self.build_menus(self.nb.get_current_page())
        self.setup_tray()
        self.tick()
        self.set_speed(self.opt["speed"])

    # ------------------------------------------------------------ settings
    def load_conf(self):
        try:
            with open(CONF) as f:
                for line in f:
                    k, _, val = line.strip().partition("=")
                    if k in ("ontop", "minuse", "hidemin", "percpu", "kernel"):
                        self.opt[k] = val == "1"
                    elif k == "speed" and val in SPEEDS:
                        self.opt[k] = val
                    elif k == "view" and val in ("large", "small", "details"):
                        self.opt[k] = val
                    elif k == "columns":
                        self.opt[k] = ",".join(c[0] for c in COLUMNS if c[0] == "name" or c[0] in val.split(","))
                    elif k == "tab" and val.isdigit():
                        self.opt[k] = min(2, int(val))
        except OSError:
            pass

    def save_conf(self):
        try:
            os.makedirs(os.path.dirname(CONF), exist_ok=True)
            with open(CONF, "w") as f:
                for k, val in self.opt.items():
                    f.write(f"{k}={int(val) if isinstance(val, bool) else val}\n")
        except OSError:
            pass

    # ------------------------------------------------------------ pages
    def _list(self, cols, store, row_h, icon=False):
        tv = Gtk.TreeView(model=store)
        tv.set_search_column(1)                          # a letter goes to the next name with it, as in every list
        tv.set_headers_clickable(True)
        for i, (title, width, align, idx) in enumerate(cols):
            col = Gtk.TreeViewColumn(title)
            col.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
            col.set_fixed_width(width)
            col.set_resizable(True)
            if icon and i == 0:
                pr = Gtk.CellRendererPixbuf()
                pr.set_padding(2, 0)
                col.pack_start(pr, False)
                col.add_attribute(pr, "pixbuf", 0)
            r = Gtk.CellRendererText()
            r.set_property("xalign", align)
            r.set_padding(4 if align < 1 else 6, 0)
            r.set_fixed_size(-1, row_h)
            r.set_property("ellipsize", Pango.EllipsizeMode.END if align == 0 else Pango.EllipsizeMode.NONE)
            col.pack_start(r, True)
            col.add_attribute(r, "text", idx)
            col.set_alignment(0.0 if align == 0 else 1.0)
            col.set_clickable(True)
            col.connect("clicked", self._sort_clicked, store, idx)
            tv.append_column(col)
        sw = Gtk.ScrolledWindow()
        sw.set_shadow_type(Gtk.ShadowType.IN)
        sw.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        sw.add(tv)
        return sw, tv

    def _sort_clicked(self, col, store, key):
        cur, order = store.get_sort_column_id()
        if cur == key:
            order = Gtk.SortType.DESCENDING if order == Gtk.SortType.ASCENDING else Gtk.SortType.ASCENDING
        else:
            order = Gtk.SortType.DESCENDING if store is self.proc_store and key in self.numeric else Gtk.SortType.ASCENDING
        store.set_sort_column_id(key, order)
        col.set_sort_indicator(False)

    def build_apps(self):
        # icon, task, status, xid, large icon
        self.app_store = Gtk.ListStore(GdkPixbuf.Pixbuf, str, str, GObject.TYPE_ULONG, GdkPixbuf.Pixbuf)
        sw, self.app_tv = self._list([("Task", 250, 0.0, 1), ("Status", 97, 0.0, 2)],
                                     self.app_store, 17, icon=True)
        rest = Gtk.TreeViewColumn("")
        rest.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
        rest.set_fixed_width(1)
        self.app_tv.append_column(rest)
        ctx = self.app_tv.get_style_context()       # one pixel left behind Status: only the white edge of that heading shows
        self.app_tv.connect('size-allocate', lambda tv, al: (ctx.add_class if rest.get_width() < 3 else ctx.remove_class)('w2k-line'))
        self.app_tv.connect("row-activated", lambda *_: self.switch_to())
        self.app_tv.connect("button-press-event", self.app_menu)
        self.app_tv.connect("popup-menu", self._key_menu, self.app_menu)
        # View > Large Icons and Small Icons: the same list; what is selected there is selected here
        self.app_iv = Gtk.IconView(model=self.app_store, text_column=1, pixbuf_column=0)
        self.app_iv.set_selection_mode(Gtk.SelectionMode.BROWSE)
        self.app_iv.connect("item-activated", lambda *_: self.switch_to())
        self.app_iv.connect("selection-changed", self._icon_selected)
        self.app_iv.connect("button-press-event", self.app_menu)
        self.app_icons = Gtk.ScrolledWindow(shadow_type=Gtk.ShadowType.IN)
        self.app_icons.add(self.app_iv)
        self.app_list = sw
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.set_margin_start(14)
        box.set_margin_end(12)
        box.set_margin_top(13)
        box.set_margin_bottom(11)
        box.pack_start(sw, True, True, 0)
        box.pack_start(self.app_icons, True, True, 0)
        bb = Gtk.Box(spacing=4)
        bb.set_margin_top(6)
        for lbl, cb in (("_End Task", self.end_task), ("_Switch To", self.switch_to),
                        ("_New Task...", self.new_task)):
            b = Gtk.Button.new_with_mnemonic(lbl)
            b.set_size_request(80, 24)
            b.get_style_context().add_class("w2k-low")
            b.connect("clicked", lambda _b, cb=cb: cb())
            bb.pack_start(b, False, False, 0)
            if lbl == "_Switch To":
                self.btn_switch = b
        al = Gtk.Box()
        al.pack_end(bb, False, False, 0)
        box.pack_start(al, False, False, 0)
        self.wnck_ok = False
        if Wnck is not None:
            try:
                Wnck.set_client_type(Wnck.ClientType.PAGER)
            except Exception:
                pass
            self.screen = Wnck.Screen.get_default()
            if self.screen is not None:
                self.wnck_ok = True
                for sig in ("window-opened", "window-closed", "active-window-changed"):
                    self.screen.connect(sig, lambda *_: GLib.idle_add(self.refresh_apps))
        return box

    def _icon_selected(self, iv):
        p = iv.get_selected_items()
        if p:
            self.app_tv.get_selection().select_path(p[0])

    def set_view(self, how):
        self.opt["view"] = how
        self.save_conf()
        self.app_list.set_visible(how == "details")
        self.app_icons.set_visible(how != "details")
        large = how == "large"
        self.app_iv.set_pixbuf_column(4 if large else 0)
        self.app_iv.set_item_orientation(Gtk.Orientation.VERTICAL if large else Gtk.Orientation.HORIZONTAL)
        self.app_iv.set_item_width(75 if large else 160)
        self.app_iv.set_item_padding(6 if large else 1)
        self.app_iv.set_row_spacing(6 if large else 0)

    def build_procs(self):
        # pid, name, pidstr, cpu, cputime, mem, mem_num, cpu_num
        # then for every column of EXTRA its text and its number
        self.proc_store = Gtk.ListStore(int, str, str, str, str, str, GObject.TYPE_INT64, float, float, *([str, float] * len(EXTRA)))
        text = {"name": 1, "pid": 2, "cpu": 3, "time": 4, "mem": 5}
        sort = {"name": 1, "pid": 0, "cpu": 8, "time": 4, "mem": 6}
        for i, k in enumerate(EXTRA):
            text[k] = 9 + 2 * i
            sort[k] = text[k] + (0 if k == "user" else 1)
        self.proc_text = text
        self.numeric = {n for k, n in sort.items() if k not in ("name", "pid", "user")}
        sw, self.proc_tv = self._list([(c[2], c[3], float(c[4]), text[c[0]]) for c in COLUMNS], self.proc_store, 14)
        self.proc_tv.get_style_context().add_class("w2k-gap")
        # numeric sorting for numeric columns (Win2K header: no sort arrows)
        self.proc_cols = dict(zip((c[0] for c in COLUMNS), self.proc_tv.get_columns()))
        for key, col in self.proc_cols.items():
            col.disconnect_by_func(self._sort_clicked)
            col.connect("clicked", self._sort_clicked, self.proc_store, sort[key])
        rest = Gtk.TreeViewColumn("")               # the rest of the header: the last column keeps its width
        rest.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
        rest.set_fixed_width(1)
        self.proc_tv.append_column(rest)
        self.proc_tv.connect('size-allocate', lambda tv, al: rest.set_visible(     # none when there is no room: it would only bring a scroll bar
            sum(c.get_width() if c is not col else c.get_fixed_width() for c in self.proc_cols.values() if c.get_visible()) + 16 < al.width))
        self.show_columns()
        self.proc_store.set_sort_column_id(0, Gtk.SortType.ASCENDING)
        self.proc_tv.connect("button-press-event", self.proc_menu)
        self.proc_tv.connect("popup-menu", self._key_menu, self.proc_menu)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.set_margin_start(14)
        box.set_margin_end(12)
        box.set_margin_top(13)
        box.set_margin_bottom(11)
        box.pack_start(sw, True, True, 0)
        b = Gtk.Button.new_with_mnemonic("_End Process")
        b.set_size_request(99, 24)
        b.get_style_context().add_class("w2k-low")
        b.connect("clicked", lambda *_: self.end_process())
        al = Gtk.Box()
        al.set_margin_top(6)
        al.pack_end(b, False, False, 0)
        box.pack_start(al, False, False, 0)
        return box

    def show_columns(self):
        on = self.opt["columns"].split(",")
        for key, col in self.proc_cols.items():
            col.set_visible(key == "name" or key in on)

    # ------------------------------------------------------------ menus
    def _item(self, menu, label, cb=None, check=None, radio_group=None, sensitive=True, accel=None):
        if radio_group is not None:
            it = Gtk.RadioMenuItem.new_with_mnemonic_from_widget(radio_group[0] if radio_group else None, label)
            radio_group.append(it)
            it.set_active(bool(check))
            it.connect("toggled", lambda w: w.get_active() and cb and cb())
        elif check is not None:
            it = Gtk.CheckMenuItem.new_with_mnemonic(label)
            it.set_active(check)
            it.connect("toggled", lambda w: cb and cb(w.get_active()))
        else:
            it = Gtk.MenuItem.new_with_mnemonic(label)
            if cb:
                it.connect("activate", lambda *_: cb())
        if accel:
            it.get_child().set_accel(*Gtk.accelerator_parse(accel))
        it.set_sensitive(sensitive)
        menu.append(it)
        return it

    def build_menus(self, tab):
        for c in self.menubar.get_children():
            self.menubar.remove(c)

        def top(label):
            mi = Gtk.MenuItem.new_with_mnemonic(label)
            m = Gtk.Menu()
            mi.set_submenu(m)
            self.menubar.append(mi)
            return m

        f = top("_File")
        self._item(f, "_New Task (Run...)", self.new_task)
        f.append(Gtk.SeparatorMenuItem())
        self._item(f, "E_xit Task Manager", self.quit)
        o = top("_Options")
        self._item(o, "_Always On Top", lambda a: self.set_opt("ontop", a), check=self.opt["ontop"])
        self._item(o, "_Minimize On Use", lambda a: self.set_opt("minuse", a), check=self.opt["minuse"])
        self._item(o, "_Hide When Minimized", lambda a: self.set_opt("hidemin", a), check=self.opt["hidemin"])
        if tab == 2:
            pass
        vmenu = top("_View")
        self._item(vmenu, "_Refresh Now", self.tick, accel="F5")
        us = Gtk.MenuItem.new_with_mnemonic("_Update Speed")
        um = Gtk.Menu()
        us.set_submenu(um)
        grp = []
        for key, lbl in (("high", "_High"), ("normal", "_Normal"), ("low", "_Low"), ("paused", "_Paused")):
            self._item(um, lbl, (lambda k=key: self.set_speed(k)), check=self.opt["speed"] == key, radio_group=grp)
        vmenu.append(us)
        vmenu.append(Gtk.SeparatorMenuItem())
        if tab == 0:
            grp = []
            for lbl, how in (("Lar_ge Icons", "large"), ("S_mall Icons", "small"), ("_Details", "details")):
                self._item(vmenu, lbl, lambda how=how: self.set_view(how), check=self.opt["view"] == how, radio_group=grp)
        elif tab == 1:
            self._item(vmenu, "_Select Columns...", self.select_columns)
        else:
            ch = Gtk.MenuItem.new_with_mnemonic("_CPU History")
            cm = Gtk.Menu()
            ch.set_submenu(cm)
            grp = []
            self._item(cm, "_One Graph, All CPUs", lambda: self.set_opt("percpu", False),
                       check=not self.opt["percpu"], radio_group=grp)
            self._item(cm, "One Graph _Per CPU", lambda: self.set_opt("percpu", True),
                       check=self.opt["percpu"], radio_group=grp)
            vmenu.append(ch)
            self._item(vmenu, "_Show Kernel Times", lambda a: self.set_opt("kernel", a), check=self.opt["kernel"])
        if tab == 0:
            wm = top("_Windows")
            self._item(wm, "Tile _Horizontally", lambda: self.arrange("htile"))
            self._item(wm, "Tile _Vertically", lambda: self.arrange("vtile"))
            self._item(wm, "_Minimize", lambda: self.arrange("min"))
            self._item(wm, "Ma_ximize", lambda: self.arrange("max"))
            self._item(wm, "_Cascade", lambda: self.arrange("cascade"))
            self._item(wm, "_Bring To Front", lambda: self.arrange("front"))
        h = top("_Help")
        self._item(h, "Task Manager _Help Topics", self.help)
        h.append(Gtk.SeparatorMenuItem())
        self._item(h, "_About Task Manager", self.about)
        self.menubar.show_all()

    def set_opt(self, k, val):
        self.opt[k] = val
        if k == "ontop":
            self.set_keep_above(val)
        self.save_conf()
        self.perf.queue_draw()

    def on_tab(self, i):
        self.opt["tab"] = i
        self.save_conf()
        self.build_menus(i)
        self.tick()
        return False

    # ------------------------------------------------------------ refresh
    def set_speed(self, key):
        self.opt["speed"] = key
        self.save_conf()
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = None
        ms = SPEEDS[key]
        if ms:
            self.timer = GLib.timeout_add(ms, self._timer)

    def _timer(self):
        self.tick()
        return True

    def tick(self):
        self.stats.update()
        self.perf.scroll += 2
        rows = self.ptable.rows(max(0.0, 100 - self.stats.cpu))
        self.nproc = len(rows)
        page = self.nb.get_current_page()
        if page == 1:
            self.refresh_procs(rows)
        elif page == 0:
            self.refresh_apps()
        else:
            self.perf.queue_draw()
        s = self.stats
        self.status.set(f"Processes: {self.nproc}", f"CPU Usage: {int(round(s.cpu))}%",
                        f"Mem Usage: {s.commit}K / {s.limit}K")
        self.update_tray()
        return False

    def refresh_procs(self, rows):
        store = self.proc_store
        index = {}
        it = store.get_iter_first()
        while it is not None:
            index[store[it][0]] = it
            it = store.iter_next(it)
        seen = set()
        want = set(self.opt["columns"].split(",")) & set(EXTRA)
        more = self.ptable.extras(rows, want) if want else {}
        for pid, name, cpu, ct, rss in rows:
            vals = [pid, name, str(pid), cpu_str(cpu), fmt_cputime(ct), fmt_k(rss), rss, float(pid), cpu]
            for k in EXTRA:
                vals += more.get(pid, {}).get(k, ("", 0))
            seen.add(pid)
            if pid in index:
                cur = list(store[index[pid]])
                if cur[1:6] != vals[1:6] or cur[9:] != vals[9:]:
                    store.set(index[pid], list(range(len(vals))), vals)
            else:
                store.append(vals)
        for pid, it in list(index.items()):
            if pid not in seen:
                store.remove(it)

    def _app_windows(self):
        if not self.wnck_ok:
            return []
        self.screen.force_update()
        mine = os.getpid()
        out = []
        for win in self.screen.get_windows():
            if win.is_skip_tasklist() or win.get_window_type() not in (
                    Wnck.WindowType.NORMAL, Wnck.WindowType.DIALOG):
                continue
            if win.get_pid() == mine:
                continue
            out.append(win)
        return out

    pinger = None

    @staticmethod
    def responding(win):
        pid = win.get_pid()
        if not pid:
            return True
        try:
            with open(f"/proc/{pid}/stat") as f:
                st = f.read()
            state = st[st.rindex(")") + 2]
        except (OSError, ValueError):
            return True
        return state not in ("T", "t", "Z")

    def refresh_apps(self):
        if not hasattr(self, "app_store"):
            return False
        wins = self._app_windows()
        store = self.app_store
        sel = self.selected_xid()
        cur = [(r[1], r[2], r[3]) for r in store]
        if self.pinger is None:
            self.pinger = ping.Pinger()
        good = self.pinger.answers([w.get_xid() for w in wins])
        new = [(w.get_name(), "Running" if w.get_xid() in good and self.responding(w) else "Not Responding", w.get_xid()) for w in wins]
        if cur != new:
            store.clear()
            for w, (name, st, xid) in zip(wins, new):
                store.append([w.get_mini_icon(), name, st, xid, w.get_icon()])
            for r in store:
                if r[3] == sel:
                    self.app_tv.get_selection().select_iter(r.iter)
                    self.app_iv.select_path(r.path)
        return False

    # ------------------------------------------------------------ tray
    def setup_tray(self):
        try:
            self.cpu_icon = Gtk.StatusIcon()
            self.cpu_icon.set_visible(False)
            self.cpu_icon.connect("button-press-event", self.tray_press)
        except Exception:
            self.cpu_icon = None

    def tray_press(self, icon, ev):
        if ev.button == 3 and ev.type == Gdk.EventType.BUTTON_PRESS:
            self.tray_menu(icon, ev.button, ev.time)
        elif ev.button == 1 and ev.type == Gdk.EventType.DOUBLE_BUTTON_PRESS:
            self.restore()
        return True

    def tray_menu(self, icon, button, when):
        """Menu 128: the right mouse button on the CPU meter by the clock"""
        m = Gtk.Menu()
        self._item(m, "_Restore", self.restore)
        self._item(m, "_Close", self.quit)
        m.append(Gtk.SeparatorMenuItem())
        self._item(m, "_Always on Top", lambda a: self.set_opt("ontop", a), check=self.opt["ontop"])
        m.show_all()
        self._tray_menu = m                     # kept, or it goes away while it is open
        m.popup(None, None, Gtk.StatusIcon.position_menu, icon, button, when)

    def update_tray(self):
        if self.cpu_icon is None:
            return
        n = min(11, int(self.stats.cpu / 100 * 11 + 0.5))
        pb = w2k.pixbuf(f"tray-{n:02d}", 16) if False else None
        p = os.path.join(w2k.DATA, f"tray-{n:02d}.png")
        try:
            self.cpu_icon.set_from_file(p)
            self.cpu_icon.set_tooltip_text(f"CPU Usage: {int(round(self.stats.cpu))}%")
            self.cpu_icon.set_visible(True)
        except Exception:
            pass

    def on_state(self, _w, ev):
        if ev.changed_mask & Gdk.WindowState.ICONIFIED and ev.new_window_state & Gdk.WindowState.ICONIFIED:
            if self.opt["hidemin"] and self.cpu_icon is not None and self.cpu_icon.is_embedded():
                self.set_skip_taskbar_hint(True)        # stays minimized: withdrawing it here races with the window manager,
                self.set_skip_pager_hint(True)          # and it came back without a frame
        return False

    def restore(self):
        self.set_skip_taskbar_hint(False)
        self.set_skip_pager_hint(False)
        self.show()
        self.deiconify()
        self.present()

    # ------------------------------------------------------------ actions
    def selected_xid(self):
        m, it = self.app_tv.get_selection().get_selected()
        return m[it][3] if it else None

    def selected_window(self):
        xid = self.selected_xid()
        if not xid or not self.wnck_ok:
            return None
        for w in self.screen.get_windows():
            if w.get_xid() == xid:
                return w
        return None

    def ts(self):
        return Gtk.get_current_event_time() or GLib.get_monotonic_time() // 1000 & 0xffffffff

    def switch_to(self):
        w = self.selected_window()
        if w is None:
            return
        w.activate(self.ts())
        if self.opt["minuse"]:
            self.iconify()

    def end_task(self):
        w = self.selected_window()
        if w is None:
            return
        name, pid, xid = w.get_name(), w.get_pid(), w.get_xid()
        w.close(self.ts())

        def check():
            wins = self._app_windows()
            if not any(x.get_xid() == xid for x in wins):
                return False
            # a hung program gets its End Program box from the window manager: show that one, not a second one from here
            for x in wins:
                if x.get_name() == "End Program - " + name:
                    x.make_above()               # Task Manager is Always On Top and would cover it
                    x.activate(self.ts())
                    return False
            tries.append(1)
            if len(tries) < 9:
                return True
            self.end_program_dialog(name, pid)
            return False
        tries = []
        GLib.timeout_add(1000, check)

    def end_program_dialog(self, name, pid):
        msg = ("Windows cannot end this program. It may need more time to complete an operation.\n\nTo return to Windows and check the status of the "
               "program, click Cancel.\n\nIf you choose to end the program immediately, you will lose "
               "any unsaved data. To end the program now, click End Now.")

        def done(i):
            if i == 0 and pid:
                self.kill(pid)
        w2k.message_box(self, f"End Program - {name}", msg, icon=None, buttons=("_End Now", "Cancel"),
                        default=1, on_done=done, text_width=320)

    def kill(self, pid, sig=signal.SIGKILL):
        try:
            os.kill(pid, sig)
            return True
        except PermissionError:
            w2k.message_box(self, "Unable to Terminate Process",
                            "The operation could not be completed.\n\nAccess is denied.", icon="warning")
        except ProcessLookupError:
            pass
        return False

    def selected_pid(self):
        m, it = self.proc_tv.get_selection().get_selected()
        return (m[it][0], m[it][1]) if it else (None, None)

    def end_process(self, tree=False):
        pid, name = self.selected_pid()
        if pid is None:
            return
        if pid in (0, 1) or pid == os.getpid():
            w2k.message_box(self, "Unable to Terminate Process",
                            "This is a critical system process. Task Manager cannot end this process.",
                            icon="warning")
            return
        if tree:
            msg = ("WARNING: Terminating a process can cause undesired results including loss of data and "
                   "system instability. The process will not be given the chance to save its state or data "
                   "before it is terminated. If this process is associated with other processes, they will "
                   "also be terminated. Are you sure you want to terminate the process tree?")
        else:
            msg = ("WARNING: Terminating a process can cause undesired results including loss of data and "
                   "system instability. The process will not be given the chance to save its state or data "
                   "before it is terminated. Are you sure you want to terminate the process?")

        def done(i):
            if i != 0:
                return
            pids = [pid]
            if tree and psutil is not None:
                try:
                    pids = [c.pid for c in psutil.Process(pid).children(recursive=True)][::-1] + [pid]
                except psutil.Error:
                    pass
            for p in pids:
                if not self.kill(p):
                    break
            GLib.timeout_add(300, self.tick)
        w2k.message_box(self, "Task Manager Warning", msg, icon="warning", buttons=("_Yes", "_No"),
                        default=1, on_done=done)

    def set_priority(self, nice):
        pid, _ = self.selected_pid()
        if not pid:
            return

        def failed():
            w2k.message_box(self, "Unable to Change Priority",
                            "The operation could not be completed.\n\nAccess is denied.", icon="warning")

        def done(i):
            if i != 0:
                return
            try:
                if os.stat("/proc/%d" % pid).st_uid != os.getuid():
                    return failed()
                os.setpriority(os.PRIO_PROCESS, pid, nice)
            except PermissionError:              # Linux lets only an administrator raise a priority: ask for the password
                p = subprocess.Popen(["pkexec", "/usr/bin/renice", "-n", str(nice), "-p", str(pid)],
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                GLib.child_watch_add(GLib.PRIORITY_DEFAULT, p.pid,
                                     lambda _p, st: failed() if os.waitstatus_to_exitcode(st) not in (0, 126) else None)
            except OSError:
                failed()
        w2k.message_box(self, "Task Manager Warning", "WARNING: Changing the priority class of this process may cause "
                        "undesired results including system instability. Are you sure you want to change the priority "
                        "class?", icon="warning", buttons=("_Yes", "_No"), default=1, on_done=done)

    def proc_menu(self, tv, ev):
        if ev.button != 3:
            return False
        p = tv.get_path_at_pos(int(ev.x), int(ev.y))
        if p:
            tv.get_selection().select_path(p[0])
        m = Gtk.Menu()
        self._item(m, "_End Process", self.end_process)
        self._item(m, "End Process _Tree", lambda: self.end_process(tree=True))
        self._item(m, "_Debug", sensitive=False)        # as in Windows 2000 without a debugger
        m.append(Gtk.SeparatorMenuItem())
        pr = Gtk.MenuItem.new_with_mnemonic("Set _Priority")
        pm = Gtk.Menu()
        pr.set_submenu(pm)
        pid, _ = self.selected_pid()
        try:
            cur = os.getpriority(os.PRIO_PROCESS, pid) if pid else 0
        except OSError:
            cur = 0
        grp = []
        for lbl, n in (("_Realtime", -20), ("_High", -10), ("_AboveNormal", -5), ("_Normal", 0),
                       ("_BelowNormal", 5), ("_Low", 19)):
            self._item(pm, lbl, (lambda n=n: self.set_priority(n)), check=(cur == n), radio_group=grp)
        m.append(pr)
        if self.ptable.ncpu > 1:                        # as in Windows 2000: only with more than one processor
            self._item(m, "Set _Affinity...", self.set_affinity, sensitive=bool(pid) and pid in self.ptable.stat)
        m.show_all()
        self._popup(m, tv, ev)
        return True

    def _key_menu(self, tv, build):
        """Shift+F10 and the menu key: the menu of the selected line, at that line"""
        path = tv.get_selection().get_selected_rows()[1]
        cell = tv.get_cell_area(path[0], tv.get_column(0)) if path else None
        area = tv.get_visible_rect()
        ev = types.SimpleNamespace(button=3, x=-1, y=-1, rect=None)
        if cell is not None and 0 <= cell.y < area.height:
            ev.x, ev.y, ev.rect = cell.x + 1, cell.y + cell.height // 2, cell
        return build(tv, ev)

    def _popup(self, m, tv, ev):
        if not isinstance(ev, types.SimpleNamespace):
            m.popup_at_pointer(ev)
            return
        rect = Gdk.Rectangle()
        rect.width = rect.height = 1
        if ev.rect is not None:
            rect.x, rect.y = ev.rect.x + 20, ev.rect.y + ev.rect.height // 2
        m.popup_at_rect(tv.get_bin_window(), rect, Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST, None)

    def set_affinity(self):
        pid, _ = self.selected_pid()
        if pid:
            AffinityDialog(self, pid)

    def app_menu(self, tv, ev):
        if ev.button != 3:
            return False
        p = tv.get_path_at_pos(int(ev.x), int(ev.y))
        m = Gtk.Menu()
        if not p:                               # menu 119: the empty part of the list
            (tv.unselect_all if tv is self.app_iv else tv.get_selection().unselect_all)()
            self._item(m, "New Task (_Run...)", self.new_task)
            m.append(Gtk.SeparatorMenuItem())
            grp = []
            for lbl, how in (("Lar_ge Icons", "large"), ("S_mall Icons", "small"), ("_Details", "details")):
                self._item(m, lbl, lambda how=how: self.set_view(how), check=self.opt["view"] == how, radio_group=grp)
            m.show_all()
            self._popup(m, tv, ev)
            return True
        (tv.select_path if tv is self.app_iv else tv.get_selection().select_path)(p if tv is self.app_iv else p[0])
        self._item(m, "_Switch To", self.switch_to)
        self._item(m, "_Bring To Front", lambda: self.arrange("front"))
        m.append(Gtk.SeparatorMenuItem())
        self._item(m, "Tile _Horizontally", lambda: self.arrange("htile"))
        self._item(m, "Tile _Vertically", lambda: self.arrange("vtile"))
        self._item(m, "_Minimize", lambda: self.arrange("min"))
        self._item(m, "Ma_ximize", lambda: self.arrange("max"))
        self._item(m, "_Cascade", lambda: self.arrange("cascade"))
        m.append(Gtk.SeparatorMenuItem())
        self._item(m, "_End Task", self.end_task)
        self._item(m, "_Go To Process", self.goto_process)
        m.show_all()
        self._popup(m, tv, ev)
        return True

    def goto_process(self):
        w = self.selected_window()
        if w is None:
            return
        pid = w.get_pid()
        self.nb.set_current_page(1)

        def sel():
            for r in self.proc_store:
                if r[0] == pid:
                    self.proc_tv.get_selection().select_iter(r.iter)
                    self.proc_tv.scroll_to_cell(r.path, None, False, 0, 0)
            return False
        GLib.timeout_add(100, sel)

    def arrange(self, how):
        wins = [self.selected_window()] if how in ("min", "max", "front") else self._app_windows()
        wins = [w for w in wins if w is not None]
        if not wins:
            return
        ts = self.ts()
        if how == "min":
            wins[0].minimize()
        elif how == "max":
            wins[0].maximize()
        elif how == "front":
            wins[0].activate(ts)
        else:
            disp = Gdk.Display.get_default()
            mon = disp.get_primary_monitor() or disp.get_monitor(0)
            wa = mon.get_workarea()
            n = len(wins)
            for i, w in enumerate(wins):
                w.unminimize(ts)
                w.unmaximize()
                if how == "htile":
                    h = wa.height // n
                    geo = (wa.x, wa.y + i * h, wa.width, h)
                elif how == "vtile":
                    ww = wa.width // n
                    geo = (wa.x + i * ww, wa.y, ww, wa.height)
                else:
                    geo = (wa.x + i * 26, wa.y + i * 26, wa.width * 3 // 4, wa.height * 3 // 4)
                mask = (Wnck.WindowMoveResizeMask.X | Wnck.WindowMoveResizeMask.Y |
                        Wnck.WindowMoveResizeMask.WIDTH | Wnck.WindowMoveResizeMask.HEIGHT)
                w.set_geometry(Wnck.WindowGravity.NORTHWEST, mask, *geo)

    def new_task(self):
        sys.path.append("/usr/local/lib/paneless")
        try:
            import policy                      # gpedit.msc
            if policy.on("NoRun"):
                policy.refuse("NoRun", self if isinstance(self, Gtk.Window) else None)
                return
        except ImportError:
            pass
        finally:
            sys.path.pop()
        NewTaskDialog(self)

    def select_columns(self):
        SelectColumnsDialog(self)

    def help(self):
        for cmd in ("paneless-help", "yelp"):
            if shutil.which(cmd):
                subprocess.Popen([cmd, "taskmgr"] if cmd == "paneless-help" else [cmd], start_new_session=True)
                return
        w2k.message_box(self, "Windows Task Manager",
                        "Task Manager shows the programs, processes and performance of your computer.",
                        icon="info")

    def about(self):
        if shutil.which("winver"):
            subprocess.Popen(["winver", "--app", "Windows Task Manager", "--icon", "utilities-system-monitor"], start_new_session=True)
            return
        w2k.message_box(self, "About Windows Task Manager",
                        "Microsoft (R) Windows Task Manager\nVersion 5.0 (Build 2195)\n"
                        "Copyright (C) 1981-1999 Microsoft Corp.", icon="info")

    def on_key(self, _w, ev):
        if ev.keyval == Gdk.KEY_Delete:
            page = self.nb.get_current_page()
            if page == 1:
                self.end_process()
                return True
            if page == 0:
                self.end_task()
                return True
        if ev.keyval == Gdk.KEY_F5:
            self.tick()
            return True
        return False

    def on_delete(self, *_):
        self.quit()
        return True

    def quit(self):
        self.save_conf()
        if self.cpu_icon is not None:
            self.cpu_icon.set_visible(False)
        self.app.quit()


def windows_program(cmd):
    """calc, notepad C:/x.txt, control mouse...: the same table of names as Start > Run and cmd.  None: not a name of it."""
    import shlex
    words = cmd.replace('"', '').lower().split()
    rows = {}
    try:
        with open("/usr/share/paneless/startmenu/programs.txt", encoding="utf-8") as f:
            for line in f:
                col = line.rstrip("\n").split("\t")
                if len(col) > 1 and not line.startswith("#"):
                    rows.setdefault(col[0], []).append(col[1:])
    except OSError:
        return None
    for n in (2, 1):                             # "control mouse" before "control"
        name = " ".join(words[:n])
        name = name[:-4] if name.endswith(".exe") else name
        for col in rows.get(name, []) if len(words) >= n else []:
            argv = shlex.split(col[0])
            if shutil.which(argv[0]) and (len(col) < 2 or os.path.exists(col[1])):
                try:
                    return argv + shlex.split(cmd, posix=True)[n:]
                except ValueError:
                    return argv
    return None


class NewTaskDialog:
    """Win2K "Create New Task" (Run dialog layout, client 347x116)."""

    def __init__(self, tm):
        d = w2k.FixedDialog("Create New Task", 347, 116, parent=tm)
        self.d, self.tm = d, tm

        def icon(cr, w):
            s = w2k.icon_surface(w, ["system-run", "application-x-executable"], 32)
            if s is not None:
                cr.set_source_surface(s, 11, 11)
                cr.paint()
        d.paint(icon)
        d.label("Type the name of a program, folder, document, or Internet resource, and "
                "Windows will open it for you.", 54, 12, width=281)
        d.label("&Open:", 11, 55, mnemonic=True)
        self.combo = Gtk.ComboBoxText.new_with_entry()
        self.combo.set_size_request(281, 21)
        for h in self.history():
            self.combo.append_text(h)
        self.entry = self.combo.get_child()
        self.entry.set_activates_default(True)
        d.fixed.put(self.combo, 54, 52)
        d.button("OK", 108, 82, self.ok, default=True)
        d.button("Cancel", 189, 82, d.destroy)
        d.button("_Browse...", 270, 82, self.browse)
        d.cancel_cb = d.destroy
        d.present_keyboard()
        self.entry.grab_focus()

    HIST = os.path.join(GLib.get_user_config_dir(), "paneless", "run-history")

    def history(self):
        try:
            with open(self.HIST) as f:
                return [line.rstrip("\n") for line in f if line.strip()][:26]
        except OSError:
            return []

    def browse(self):
        fc = Gtk.FileChooserDialog(title="Browse", parent=self.d, action=Gtk.FileChooserAction.OPEN)
        fc.add_buttons("_Open", Gtk.ResponseType.OK, "Cancel", Gtk.ResponseType.CANCEL)
        if fc.run() == Gtk.ResponseType.OK:
            self.entry.set_text(GLib.shell_quote(fc.get_filename()))
        fc.destroy()

    def ok(self):
        cmd = self.entry.get_text().strip()
        if not cmd:
            return
        try:
            argv = GLib.shell_parse_argv(os.path.expanduser(cmd))[1]
        except GLib.Error:
            argv = [cmd]
        argv = windows_program(cmd) or argv
        target = os.path.expanduser(argv[0])
        try:
            if len(argv) == 1 and (os.path.isdir(target) or (os.path.exists(target) and not os.access(target, os.X_OK))
                                   or "://" in target):
                subprocess.Popen(["xdg-open", target], start_new_session=True)
            else:
                subprocess.Popen(argv, start_new_session=True)
        except OSError:
            w2k.message_box(self.d, cmd,
                            f"Windows cannot find '{cmd}'. Make sure you typed the name correctly, and then "
                            "try again. To search for a file, click the Start button, and then click Search.",
                            icon="error")
            return
        hist = [cmd] + [h for h in self.history() if h != cmd]
        try:
            os.makedirs(os.path.dirname(self.HIST), exist_ok=True)
            with open(self.HIST, "w") as f:
                f.write("\n".join(hist[:26]) + "\n")
        except OSError:
            pass
        self.d.destroy()


def template(tm, number):
    """A dialog of taskmgr.exe by its template; run() it, then destroy() it"""
    import tpl
    d = tpl.dlg(tm, "taskmgr", number)
    d.get_style_context().add_class("paneless-sec")
    d.set_skip_taskbar_hint(True)
    return d


class SelectColumnsDialog:
    """View > Select Columns... (dialog 121)"""

    def __init__(self, tm):
        d = template(tm, 121)
        on = tm.opt["columns"].split(",")
        for key, cid, *_ in COLUMNS:
            d.page.check(cid, key in on)
        d.page.sensitive(1061, False)
        for cid in NOSOURCE:
            d.page.sensitive(cid, False)
        d.show_all()
        if d.run() == Gtk.ResponseType.OK:
            tm.opt["columns"] = ",".join(k for k, cid, *_ in COLUMNS if k == "name" or d.page.check(cid))
            tm.save_conf()
            tm.show_columns()
            tm.tick()
        d.destroy()


class AffinityDialog:
    """Set Affinity... (dialog 124): the processors a process may run on"""

    def __init__(self, tm, pid):
        try:
            now = os.sched_getaffinity(pid)
        except OSError:
            return self.failed(tm)
        d = template(tm, 124)
        n = min(32, os.cpu_count() or 1)
        for i in range(32):
            d.page.check(2000 + i, i in now)
            d.page.sensitive(2000 + i, i < n)
        d.show_all()
        while d.run() == Gtk.ResponseType.OK:
            want = {i for i in range(n) if d.page.check(2000 + i)}
            if not want:
                w2k.message_box(d, "Invalid Option", "The process must have affinity with at least one processor.", icon="warning")
                continue
            if want != {i for i in now if i < 32}:
                self.apply(tm, pid, want | {i for i in now if i >= 32})
            break
        d.destroy()

    def apply(self, tm, pid, cpus):
        try:
            if os.stat("/proc/%d" % pid).st_uid != os.getuid():
                raise PermissionError
            for t in os.listdir("/proc/%d/task" % pid):         # every thread, as Windows does
                try:
                    os.sched_setaffinity(int(t), cpus)
                except ProcessLookupError:
                    pass
        except PermissionError:                                 # somebody else's process: an administrator's password
            p = subprocess.Popen(["pkexec", "/usr/bin/taskset", "-a", "-c", "-p", ",".join(map(str, sorted(cpus))), str(pid)],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            GLib.child_watch_add(GLib.PRIORITY_DEFAULT, p.pid,
                                 lambda _p, st: self.failed(tm) if os.waitstatus_to_exitcode(st) not in (0, 126) else None)
        except OSError:
            self.failed(tm)

    @staticmethod
    def failed(tm):
        w2k.message_box(tm, "Unable to Access or Set Process Affinity",
                        "The operation could not be completed.\n\nAccess is denied.", icon="warning")


class App(Gtk.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID)
        self.win = None

    def do_activate(self):
        if self.win is None:
            self.win = TaskManager(self)
        else:
            self.win.restore()


def main():
    GLib.set_prgname("taskmgr")
    GLib.set_application_name("Windows Task Manager")
    tab = None
    for a in sys.argv[1:]:
        if a.startswith("--tab="):
            tab = int(a.split("=", 1)[1])
    app = App()
    if tab is not None:
        def set_tab(*_):
            if app.win:
                app.win.nb.set_current_page(tab)
        app.connect("activate", lambda *_: GLib.idle_add(set_tab))
    app.run([sys.argv[0]])


if __name__ == "__main__":
    main()
