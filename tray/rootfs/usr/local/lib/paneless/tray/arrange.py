"""PANELESS: Cascade / Tile Windows / Undo and the Quick Launch toggle of the Windows 2000 taskbar menu.

Like Windows 2000: minimized windows are left alone, windows that cannot be resized keep their size, a window
that was maximized is restored first, and "Undo Cascade" / "Undo Tile" puts everything back. The undo list is
$XDG_RUNTIME_DIR/paneless-taskbar-undo; its first line is the word the menu shows after "Undo".
"""
import json
import math
import os
import subprocess
import sys
import time

RUN = os.environ.get("XDG_RUNTIME_DIR") or "/tmp"
UNDO = os.path.join(RUN, "paneless-taskbar-undo")
CONF = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "paneless")
STEP = 22           # Windows 2000: sizing frame 4 + caption 18


def windows():
    import gi
    gi.require_version("Wnck", "3.0")
    gi.require_version("Gdk", "3.0")
    from gi.repository import Gdk, Wnck
    Gdk.init([])
    scr = Wnck.Screen.get_default()
    scr.force_update()
    here = scr.get_active_workspace()
    out = [w for w in scr.get_windows_stacked()           # bottom to top: the active window ends in front
           if w.get_window_type() in (Wnck.WindowType.NORMAL, Wnck.WindowType.DIALOG, Wnck.WindowType.UTILITY)
           and not w.is_skip_tasklist() and (here is None or w.is_visible_on_workspace(here) or w.is_minimized() and w.is_on_workspace(here))]
    disp = Gdk.Display.get_default()
    mon = disp.get_primary_monitor() or disp.get_monitor(0)
    a, s = mon.get_workarea(), mon.get_scale_factor()
    return Wnck, disp, scr, out, (a.x * s, a.y * s, a.width * s, a.height * s), s


def place(Wnck, w, x, y, wd, ht, resize=True):
    m = Wnck.WindowMoveResizeMask
    mask = m.X | m.Y | (m.WIDTH | m.HEIGHT if resize else 0)
    # x, y are the frame's corner: libwnck adds the frame size itself, so STATIC (NORTHWEST would add it twice)
    w.set_geometry(Wnck.WindowGravity.STATIC, mask, int(x), int(y), int(wd), int(ht))


def settle(done, limit=1.0):
    """Let the window manager answer: run events until done() holds, then a moment more for the new size."""
    from gi.repository import GLib
    ctx, end, extra = GLib.MainContext.default(), time.monotonic() + limit, None
    while time.monotonic() < end:
        while ctx.pending():
            ctx.iteration(False)
        if extra is None and done():
            extra = time.monotonic() + 0.1
        if extra and time.monotonic() > extra:
            return
        time.sleep(0.01)


def tiles(n, area, vertical):
    """The grid of Windows' TileWindows: 2 or 3 windows in one row or column, 4 as 2 x 2, and so on."""
    x, y, w, h = area
    sq = math.isqrt(n)
    cols = n // sq if vertical else sq
    rows, extra = n // cols, n % cols
    for c in range(cols):
        r = rows + (1 if c >= cols - extra else 0)      # the last columns take the windows left over
        x0, x1 = x + c * w // cols, x + (c + 1) * w // cols
        for i in range(r):
            y0, y1 = y + i * h // r, y + (i + 1) * h // r
            yield x0, y0, x1 - x0, y1 - y0


def stamp():
    import gi
    gi.require_version("GdkX11", "3.0")
    from gi.repository import Gdk, GdkX11
    return GdkX11.x11_get_server_time(Gdk.get_default_root_window())


def chosen(ids):
    """The windows of several taskbar buttons picked with Ctrl, in the order of the screen."""
    Wnck, disp, scr, wins, area, scale = windows()
    return [w for w in wins if w.get_xid() in ids]


def some(how, ids):
    """Restore, Minimize, Close in the menu of several taskbar buttons."""
    wins = chosen(ids)
    from gi.repository import Gdk
    for w in wins:
        now = stamp()
        if how == "minimizethese":
            w.minimize()
        elif how == "closethese":
            w.close(now)                    # asks the program, which may ask about unsaved work
        else:
            if w.is_minimized():
                w.unminimize(now)
            elif w.is_maximized():
                w.unmaximize()
    Gdk.Display.get_default().sync()


def arrange(how, ids=None):
    Wnck, disp, scr, wins, area, scale = windows()
    if ids:
        wins = [w for w in wins if w.get_xid() in ids]
        small = [w for w in wins if w.is_minimized()]
        for w in small:
            w.unminimize(stamp())
        if small:
            settle(lambda: not any(w.is_minimized() for w in small))
    wins = [w for w in wins if not w.is_minimized()]
    if not wins:
        return
    full = [w for w in wins if w.is_maximized()]
    if full:                                    # a resize sent before the restore is finished gets lost
        for w in full:
            w.unmaximize()
        settle(lambda: not any(w.is_maximized() for w in full))
    save = [[w.get_xid(), w in full, *w.get_geometry()] for w in wins]
    can = lambda w: bool(w.get_actions() & Wnck.WindowActions.RESIZE)
    if how == "cascade":
        x, y, wd, ht = area
        step, i = STEP * scale, 0
        for w in wins:
            if (i + 1) * step + ht * 3 // 4 > ht:
                i = 0
            place(Wnck, w, x + i * step, y + i * step, wd * 3 // 4, ht * 3 // 4, can(w))
            i += 1
    else:
        # the window in front gets the first tile
        for w, t in zip(reversed(wins), tiles(len(wins), area, how == "tilev")):
            place(Wnck, w, *t, can(w))
    if ids:                                     # in front of the windows that were not chosen
        for w in wins:
            w.activate(stamp())
    disp.sync()
    with open(UNDO + ".tmp", "w") as f:
        f.write(("Cascade" if how == "cascade" else "Tile") + "\n" + json.dumps(save) + "\n")
    os.replace(UNDO + ".tmp", UNDO)


def undo():
    out = subprocess.run(["xprop", "-root", "-notype", "_NET_SHOWING_DESKTOP"], capture_output=True, text=True).stdout
    if out.strip().endswith("= 1"):
        subprocess.run(["wmctrl", "-k", "off"])
        return
    try:
        with open(UNDO) as f:
            f.readline()
            save = json.loads(f.readline())
        os.unlink(UNDO)
    except (OSError, ValueError):
        return
    Wnck, disp, scr, wins, _area, _s = windows()
    by = {w.get_xid(): w for w in wins}
    for xid, maxed, x, y, wd, ht in save:
        w = by.get(xid)
        if w is None:
            continue
        place(Wnck, w, x, y, wd, ht, bool(w.get_actions() & Wnck.WindowActions.RESIZE))
        if maxed:
            w.maximize()
    disp.sync()


def xfq(*a):
    return subprocess.run(["xfconf-query", "-c", "xfce4-panel", *a], capture_output=True, text=True).stdout


def quicklaunch():
    """Toolbars > Quick Launch: take Show Desktop and the unlabelled launchers out of the taskbar, or put them back."""
    ids_prop = "/panels/panel-1/plugin-ids"
    ids = [int(i) for i in xfq("-p", ids_prop).splitlines() if i.strip().isdigit()]     # not the "N items" line
    flag = os.path.join(CONF, "quicklaunch-off")
    if os.path.exists(flag):
        with open(flag) as f:
            back = json.load(f)
        for pos, i in back:
            if i not in ids:
                ids.insert(min(pos, len(ids)), i)
        os.unlink(flag)
    else:
        def ours(i):
            t = xfq("-p", "/plugins/plugin-%d" % i).strip()
            return t == "showdesktop" or t == "launcher" and \
                xfq("-p", "/plugins/plugin-%d/show-label" % i).strip() != "true"
        gone = [[pos, i] for pos, i in enumerate(ids) if ours(i)]
        if not gone:
            return
        os.makedirs(CONF, exist_ok=True)
        with open(flag, "w") as f:
            json.dump(gone, f)
        ids = [i for i in ids if i not in [g[1] for g in gone]]
    args = ["-p", ids_prop, "--force-array"]
    for i in ids:
        args += ["-t", "int", "-s", str(i)]
    xfq(*args)
    subprocess.run(["xfce4-panel", "-r"])         # the panel reads its plugin list only when it starts


if __name__ == "__main__":
    verb = sys.argv[1] if len(sys.argv) > 1 else ""
    ids = {int(a, 0) for a in sys.argv[2:]}
    if verb in ("restore", "minimizethese", "closethese"):
        some(verb, ids)
    else:
        {"undo": undo, "quicklaunch": quicklaunch}.get(verb, lambda: arrange(verb, ids))()
