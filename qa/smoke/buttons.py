#!/usr/bin/env python3
"""buttons.py: the third part of every.py. Opens every settings window, goes through every page and presses every button that opens something ("Advanced...", "Settings...", "Printing Preferences..."),
also in the windows those open (two levels). Reports tracebacks, our programs falling back to a stock Linux one, and buttons after which nothing happened.
Run arguments.py first (it makes the connections, the printer and the files), then as the user:  asowner "python3 /root-readable/buttons.py"; writes /tmp/buttons.txt.
ONLY=regex limits the windows. Never run it on a machine that matters: it presses everything it finds."""
import ast, os, re, subprocess, sys, tempfile, time
import gi
gi.require_version('Atspi', '2.0')
from gi.repository import Atspi

SKIP = re.compile(r'^(OK|Cancel|Close|Yes|No|Help|Apply|Start|Finish|Next.*|.*Back|Exit|Disable|Disconnect|Restart.*|Shut.*|Log ?off|Lock.*|Connect|Install|Uninstall|Format|Update Now|Defragment|\s*|\?|Minimize|Maximize|Up|Down|Decrement|Increment|Open|Test)$', re.I)
# buttons that act at once and open nothing: silence is right
QUIET = re.compile(r'Restore|Default|Clear|Reset|Add|Remove|Move|Delete|Select|Preview|Save|Play|Stop|Refresh|Move|Copy|Enable|Use Current|Use Blank|Set |Synchronize|Collapse|Expand|Show|Hide|Print Test', re.I)
STOCK = re.compile(r'nm-connection-editor|system-config-printer|gcr-|thunar|mousepad|xfce4-|gnome-|zenity|blueman|pavucontrol|seahorse|software-properties', re.I)
ONLY = re.compile(os.environ.get('ONLY', '.'))
OUT = open('/tmp/buttons.txt', 'w')
D = os.path.expanduser('~/argtest')
count = bad = 0


def say(t):
    print(t, file=OUT, flush=True)


def windows():
    r = {}
    for line in subprocess.run(['wmctrl', '-lpx'], capture_output=True, text=True).stdout.splitlines():
        f = line.split(None, 5)
        if len(f) > 4 and f[3] not in ('xfce4-panel.Xfce4-panel', 'xfdesktop.Xfdesktop'):     # taskbar and desktop may get new windows (monitor page): never close them
            r[f[0]] = (int(f[2]), f[3], f[5] if len(f) > 5 else '')
    return r


def press_no(w):
    """a question with only Yes and No has no working X, as in Windows"""
    for top in tops(w[0]) if w else ():
        if top:                                              # not by its name: GTK calls a message box "Question", whatever its title says
            names = {(n.get_name() or '').replace('_', ''): n for n in walk(top) if n.get_role() == Atspi.Role.PUSH_BUTTON and showing(n)}
            if set(names) == {'Yes', 'No'}:
                try:
                    return names['No'].do_action(0)
                except Exception:
                    return False
    return False


def close(ids):
    for _ in range(3):
        left = [k for k in ids if k in windows()]
        if not left:
            return
        for k in reversed(left):
            if not press_no(windows().get(k)):
                subprocess.run(['wmctrl', '-ic', k])
        time.sleep(0.5)
    for k in ids:                                            # a window that does not close: end its program
        w = windows().get(k)
        if w and w[0] and w[0] != os.getpid():
            subprocess.run(['kill', str(w[0])])


def tops(pid):
    """accessible top-level windows of a program"""
    d = Atspi.get_desktop(0)
    d.clear_cache()
    for i in range(d.get_child_count()):
        a = d.get_child_at_index(i)
        try:
            if a and a.get_process_id() == pid:
                return [a.get_child_at_index(j) for j in range(a.get_child_count())]
        except Exception:
            pass
    return []


def walk(n, depth=0):
    if n is None or depth > 40:
        return
    yield n
    try:
        for i in range(min(n.get_child_count(), 300)):
            yield from walk(n.get_child_at_index(i), depth + 1)
    except Exception:
        return


def showing(n):
    s = n.get_state_set()
    return s.contains(Atspi.StateType.SHOWING) and s.contains(Atspi.StateType.SENSITIVE)


def buttons(top):
    r = []
    for n in walk(top):
        try:
            if n.get_role() == Atspi.Role.PUSH_BUTTON and showing(n) and n.get_n_actions():
                name = (n.get_name() or '').replace('_', '')
                if not SKIP.match(name.strip()):
                    r.append((name, n))
        except Exception:
            pass
    return r


def lists(top):
    return [n for n in walk(top) if n.get_role() == Atspi.Role.PAGE_TAB_LIST]


def log_text(log, pos):
    with open(log, 'rb') as f:
        f.seek(pos)
        return f.read().decode('utf-8', 'replace')


def press_all(pid, title, trail, log, level, start):
    """every page, every button of the window called title of program pid"""
    global count, bad
    top = next((t for t in tops(pid) if t and (t.get_name() or '') == title), None)
    if top is None:
        return
    pages = lists(top)
    n = pages[0].get_child_count() if pages else 1
    for page in range(n):
        name = ''
        if pages:
            try:
                pages = lists(top) or pages                  # asked again: after a box was open the old answers can be empty, and the page was left out
                name = pages[0].get_child_at_index(page).get_name() or str(page)
                pages[0].select_child(page)
                time.sleep(0.7)
            except Exception as e:
                say('      page %d: %s' % (page, e))
                continue
        done = set()
        while True:
            todo = [(b, x) for b, x in buttons(top) if b not in done]
            if not todo:
                break
            b, x = todo[0]
            done.add(b)
            where = trail + (' > ' + name if name else '') + ' > [' + b + ']'
            before, pos = windows(), os.path.getsize(log)
            if start not in before:
                say('GONE  ' + where + ' (the window closed)')
                return
            count += 1
            try:
                x.do_action(0)
            except Exception as e:
                say('      %s: %s' % (where, e))
                continue
            new = {}
            for _ in range(12):
                time.sleep(0.4)
                new = {k: v for k, v in windows().items() if k not in before}
                if new:
                    time.sleep(0.8)
                    new = {k: v for k, v in windows().items() if k not in before}
                    break
            text = log_text(log, pos)
            stock = [v for v in new.values() if STOCK.search(v[1])]
            fault = 'Traceback' in text or 'could not be loaded' in text or stock
            bad += bool(fault)
            state = 'BAD   ' if fault else 'ok    ' if new else 'quiet ' if QUIET.search(b) else 'NONE  '
            say(state + where + ' | ' + '; '.join('%s [%s]' % (v[2], v[1]) for v in new.values()))
            if fault or state == 'NONE  ':
                say('\n'.join('      ' + t for t in text.strip().splitlines()[-9:]))
            if level < 2:
                for k, v in list(new.items()):
                    if k in windows():
                        press_all(v[0], v[2], where, log, level + 1, k)
            close(list(new))


def commands():
    for prog in ('/usr/local/bin/paneless-cpl', '/usr/local/bin/paneless-cpl2'):
        for node in ast.walk(ast.parse(open(prog, encoding='utf-8').read())):
            if isinstance(node, ast.Assign) and getattr(node.targets[0], 'id', '') == 'APPLETS' and isinstance(node.value, ast.Dict):
                for k in node.value.keys:
                    yield [prog, k.value]
    c = '/usr/local/bin/paneless-cpl2'
    vpn, ovpn, pppoe = ('11111111-0000-4000-8000-00000000000%d' % i for i in (1, 2, 3))
    dev = [x.split(':')[0] for x in subprocess.run(['nmcli', '-t', '-f', 'DEVICE,TYPE', 'dev'], capture_output=True, text=True).stdout.splitlines() if x.endswith(':ethernet')][0]
    uuid = subprocess.run(['nmcli', '-g', 'GENERAL.CON-UUID', 'dev', 'show', dev], capture_output=True, text=True).stdout.strip()
    for a in (['connection', dev, 'Local Area Connection', 'Card', 'ethernet', uuid], ['tcpip', uuid], ['certificate', D + '/a.crt'], ['printerprops', 'ArgPrinter'], ['printerprefs', 'ArgPrinter'],
              ['printserver'], ['netconnect', vpn], ['netprops', vpn], ['netprops', ovpn], ['netprops', pppoe], ['sysdlg', 'startup'], ['sysdlg', 'performance'], ['driveprops', '/'], ['sharing', D + '/folder']):
        yield [c] + a
    yield ['paneless-netstatus', dev]
    yield ['paneless-folderoptions']
    yield ['paneless-taskbar-props']


seen = set()
for cmd in commands():
    label = ' '.join(os.path.basename(x) for x in cmd)
    if label in seen or not ONLY.search(label):
        continue
    seen.add(label)
    before = windows()
    log = tempfile.mktemp(prefix='btn', dir='/tmp')
    p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=open(log, 'wb'), stderr=subprocess.STDOUT, start_new_session=True)
    new = {}
    for _ in range(25):
        time.sleep(0.4)
        new = {k: v for k, v in windows().items() if k not in before}
        if new:
            break
    time.sleep(1.2)
    new = {k: v for k, v in windows().items() if k not in before}
    say('== ' + label + ' | ' + '; '.join(v[2] for v in new.values()))
    for k, v in list(new.items()):
        try:
            press_all(v[0], v[2], label, log, 0, k)
        except Exception as e:
            say('      test stopped here: %r' % e)
    close([k for k in windows() if k not in before])
    if p.poll() is None:
        try:
            os.killpg(p.pid, 15)
        except ProcessLookupError:
            pass
    os.unlink(log)
say('%d buttons, %d bad' % (count, bad))
