"""Toolbars of the taskbar (Toolbars in the taskbar's menu): add, remove, New Toolbar...

  toolbars.py add address|links|desktop     toolbars.py add folder PATH
  toolbars.py remove address|links|desktop|NUMBER                 toolbars.py new

One group per panel plugin in ~/.config/paneless/toolbars.conf; the plugin itself is paneless-toolbar.
"""
import configparser
import os
import subprocess
import sys

CONF = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "paneless", "toolbars.conf")
IDS = "/panels/panel-1/plugin-ids"


def xfq(*a):
    return subprocess.run(["xfconf-query", "-c", "xfce4-panel", *a], capture_output=True, text=True).stdout


def load():
    cp = configparser.ConfigParser(interpolation=None)
    cp.optionxform = str
    try:
        cp.read(CONF)
    except configparser.Error:
        pass
    return cp


def save(cp):
    os.makedirs(os.path.dirname(CONF), exist_ok=True)
    with open(CONF + ".tmp", "w") as f:
        cp.write(f, space_around_delimiters=False)
    os.replace(CONF + ".tmp", CONF)


def ids():
    return [int(i) for i in xfq("-p", IDS).splitlines() if i.strip().isdigit()]         # not the "N items" line


def set_ids(new):
    a = ["-p", IDS, "--force-array"]
    for i in new:
        a += ["-t", "int", "-s", str(i)]
    xfq(*a)
    subprocess.run(["xfce4-panel", "-r"])                 # the panel reads its plugin list only when it starts


def kind_of(i):
    return xfq("-p", "/plugins/plugin-%d" % i).strip()


def add(kind, path=None):
    home = os.path.expanduser("~")
    cp, have = load(), ids()
    if not have:                                           # the list could not be read: never write a taskbar without its parts
        return
    for g in cp.sections():                               # left over from a taskbar that was reset
        if not (g.isdigit() and int(g) in have):
            cp.remove_section(g)
    if kind == "desktop":
        path, name = subprocess.run(["xdg-user-dir", "DESKTOP"], capture_output=True, text=True).stdout.strip(), "Desktop"
    elif kind == "links":
        path, name = os.path.join(home, "Favorites", "Links"), "Links"
        os.makedirs(path, exist_ok=True)
    elif kind == "address":
        name = "Address"
    else:
        path = os.path.abspath(path)
        name = os.path.basename(path) or path
    if any(cp[g].get("Kind") == kind and cp[g].get("Path") == path for g in cp.sections()):
        return
    known = [int(l.split("-")[1].split("/")[0]) for l in xfq("-l").splitlines() if l.startswith("/plugins/plugin-")]
    n = max(have + known + [29]) + 1
    cp[str(n)] = {"Kind": kind, "Name": name, **({"Path": path} if path else {}), "Small": "true", "Text": "true", "Title": "true"}
    save(cp)
    xfq("-p", "/plugins/plugin-%d" % n, "-n", "-t", "string", "-s", "paneless-toolbar")
    at = next((k for k, i in enumerate(have) if kind_of(i) == "systray"), len(have))    # left of the notification area
    set_ids(have[:at] + [n] + have[at:])


def remove(what):
    cp, gone = load(), []
    for g in cp.sections():
        if g == what or cp[g].get("Kind") == what:
            gone.append(int(g))
            cp.remove_section(g)
    save(cp)
    if gone:
        rest = [i for i in ids() if i not in gone]
        if not rest:
            return
        set_ids(rest)
        for i in gone:
            xfq("-p", "/plugins/plugin-%d" % i, "-r")


def new():
    sys.path.insert(0, "/usr/local/lib/paneless/filedlg")
    from paneless_filedlg.browse import BrowseDialog
    from paneless_filedlg.request import Request
    r = Request()
    r.title = "Choose a folder"
    d = BrowseDialog(r)
    d.set_title("New Toolbar")
    d.set_skip_taskbar_hint(True)
    r = d.run()
    path = r.paths[0] if r.ok and r.paths else None
    if path and os.path.isdir(path):
        add("folder", path)


if __name__ == "__main__":
    a = sys.argv[1:] + ["", "", ""]
    if a[0] == "add" and a[1] in ("address", "links", "desktop") or a[0] == "add" and a[1] == "folder" and a[2]:
        add(a[1], a[2] or None)
    elif a[0] == "remove" and a[1]:
        remove(a[1])
    elif a[0] == "new":
        new()
    else:
        print(__doc__.strip())
        sys.exit(2)
