#!/usr/bin/env python3
"""Uses the wizard of harness.py with real keys and clicks and writes down everything it decides: focus, default button, Tab order, texts,
places, which page follows, what the boxes answer, what would be started, what the engine was asked. Same script for the old and the new
wizard: the two lists must be the same. usage: DISPLAY=:N behave.py WORKDIR OUT.txt [quit|back|install|advanced|fail]"""
import os, re, socket, subprocess, sys, time
work, out, how = sys.argv[1], open(sys.argv[2], "w"), (sys.argv[3:] or ["install"])[0]


def say(code):
    c = socket.socket(socket.AF_UNIX); c.connect(work + "/say"); c.sendall(code.encode()); c.shutdown(1)
    return c.makefile().read()


def note(*a):
    print(*a, file=out, flush=True)


say('''
def d(x):
    if x is None: return "-"
    t = getattr(x, "get_label", None) or getattr(x, "get_text", None)
    v = t() if t and not (isinstance(x, Gtk.Entry) and not x.get_visibility()) else ""
    return type(x).__name__ + ":" + str(v)
def boxes(): return [t for t in Gtk.Window.list_toplevels() if isinstance(t, Gtk.Dialog) and t.get_visible()]
def tree(x, o, top):
    if isinstance(x, (Gtk.Label, Gtk.Button, Gtk.Entry, Gtk.Image, Gtk.ProgressBar, Gtk.ComboBox, Gtk.TreeView)) and x.get_mapped():
        p = x.translate_coordinates(top, 0, 0)
        o.append("%s @%s %dx%d%s%s" % (d(x), p, x.get_allocated_width(), x.get_allocated_height(), "" if x.is_sensitive() else " grey", " focusable" if x.get_can_focus() else ""))
    if isinstance(x, Gtk.Container): x.forall(lambda c: tree(c, o, top))
def state():
    b = boxes()
    n = next(n for n, p in z.pages.items() if p is z.page)
    w = b[0] if b else z
    return "%s busy=%s box=%s | focus %s | default %s" % (n, z.busy, [(t.get_title(), t.get_property("text") if isinstance(t, Gtk.MessageDialog) else "") for t in b], d(w.get_focus()), d(w.get_default_widget()))
''')


def state():
    return say("print(state())").strip()


def settle():
    a = None
    for _ in range(40):
        time.sleep(0.3)
        b = state()
        if a == b and "busy=False" in b:
            break
        a = b
    return b


def do(what, *cmd):
    if cmd:
        subprocess.run(["xdotool", *cmd], check=True)
    note("%-26s -> %s" % (what, settle()))


def key(k):
    do("key " + k, "key", k)


def tabs(n):
    for k in ("Tab", "shift+Tab"):
        o = []
        for _ in range(n):
            subprocess.run(["xdotool", "key", k]); time.sleep(0.12)
            o.append(say("b = boxes(); print(d((b[0] if b else z).get_focus()))").strip())
        note("   ", k, o)


def look():
    """places are given from the corner of the page (new wizard: 3,22 inside its window)"""
    note(say('''
b = boxes(); w = b[0] if b else z; o = []; tree(w.get_child(), o, w.get_child())
print("    " + "\\n    ".join(o))''').rstrip())


def x_button():
    """the middle of the X of the box, else of the wizard, on the screen"""
    r = say('''
b = boxes(); w = b[0] if b else z; g = w.get_window(); k = w.get_scale_factor(); _, x, y = g.get_origin(); f = getattr(w, "get_decorated")()
print((x + w.get_allocated_width() - (13 if not f else 10)) * k, (y + (12 if not f else -10)) * k)''').split()
    return r


def click_x(name):
    do("X of " + name, "mousemove", *x_button(), "click", "1")


def click(label):
    r = say('''
b = boxes(); w = b[0] if b else z; hit = []
def f(c):
    if isinstance(c, Gtk.Button) and (c.get_label() or "").replace("_", "") == %r and c.get_mapped(): hit.append(c)
    if isinstance(c, Gtk.Container): c.forall(f)
f(w.get_child()); c = hit[0]; _, x, y = w.get_window().get_origin(); p = c.translate_coordinates(w, c.get_allocated_width() // 2, c.get_allocated_height() // 2); k = w.get_scale_factor()
print((x + p[0]) * k, (y + p[1]) * k)''' % label).split()
    do("click " + label, "mousemove", *r, "click", "1")


def page(n):
    note("== " + n, "|", settle()); look(); tabs(n=8)


def quits(name):
    """every way to leave, each answered No; and nothing happens where leaving is not possible"""
    key("Escape"); look(); tabs(3); key("Escape")
    key("alt+F4"); key("Return")
    click_x(name); key("alt+n"); click_x(name); click_x("the box")


def end():
    time.sleep(1)
    note("end of wizard:", *[l for l in open(work + "/wiz.log").read().split("\n") if l.startswith("exit code")] or ["still there: " + state() + " " + say("print([a for i, a in enumerate(started) if a not in started[:i]])")])
    calls = [l.strip() for l in open(work + "/faults.calls") if "/meta/status" not in l]
    note("engine:"); note("\n".join("   " + c for i, c in enumerate(calls) if not i or c != calls[i - 1]))


for _ in range(100):
    if state().startswith("regional busy=False"):
        break
    time.sleep(0.2)
say("z.get_scale_factor() > 1 and z.move(20, 150)")      # Xvfb without RandR keeps the pointer in the left half
time.sleep(1)
page("regional"); quits("regional")
key("alt+c"); look(); tabs(3); key("e"); key("Down"); key("Return"); note(say("print(z.page.locale if hasattr(z.page, 'locale') else '')").strip())
key("alt+u"); key("Escape")
if how == "quit":
    key("Escape"); subprocess.run(["xdotool", "key", "alt+y"]); time.sleep(3)
elif how == "back":
    say("GLib.timeout_add(1, lambda: z.set_focus(z.back) and False)"); subprocess.run(["xdotool", "key", "alt+b"]); time.sleep(3)
else:
    key("Return") if "Next" in state().split("default")[1] else click("Next >")
    page("network"); quits("network"); key("alt+b"); key("alt+n"); key("alt+n")
    page("personalize"); key("Return"); look(); click("OK"); subprocess.run(["xdotool", "type", "Max Muster"]); key("Return")
    page("account"); key("alt+n"); key("Return")
    say("z.page.pw.grab_focus()"); subprocess.run(["xdotool", "type", "Secret-1"]); key("Return"); click_x("the box")
    note(say("print(d(z.get_focus()), len(z.page.pw.get_text()), len(z.page.pw2.get_text()))").strip())
    say("z.page.pw.grab_focus()"); subprocess.run(["xdotool", "type", "Secret-1"]); say("z.page.pw2.grab_focus()"); subprocess.run(["xdotool", "type", "Secret-1"]); key("Return")
    page("datetime"); key("alt+t"); key("Down"); key("Escape"); key("alt+n"); note(say("print([w for w in [z.page.combo.get_active_id() if hasattr(z.page, 'combo') else 0]])").strip())
    if "datetime" in state(): click("Next >")
    page("disks"); quits("disks"); key("alt+a"); look(); key("Return"); key("alt+a"); click_x("the box")
    if how == "advanced":
        key("alt+a"); subprocess.run(["xdotool", "key", "alt+y"]); time.sleep(4)
    else:
        key("alt+n"); page("confirm"); key("Return"); key("alt+n"); quits("confirm"); key("alt+b"); key("alt+n")
        open(work + "/faults", "w").write("slow=3" + (" fail" if how == "fail" else ""))
        subprocess.run(["xdotool", "key", "alt+i"]); time.sleep(1.5)
        note("== copy |", state())
        for k in ("Escape", "alt+F4", "Return", "alt+b", "alt+n"):
            subprocess.run(["xdotool", "key", k]); time.sleep(0.2); note("key", k, "->", state())
        subprocess.run(["xdotool", "mousemove", *x_button(), "click", "1"]); time.sleep(0.3); note("X ->", state())
        for _ in range(200):
            if state().split()[0] in ("finish", "failed"):
                break
            time.sleep(0.2)
        page("end")
        try:
            click_x("end"); key("Escape"); key("alt+F4")
        except OSError:
            note("the wizard has ended")
            raise SystemExit(end())
        note("started", say("print([a for i, a in enumerate(started) if a not in started[:i]])").strip())
        subprocess.run(["xdotool", "key", "Return"]); time.sleep(2)
end()
