#!/usr/bin/env python3
"""every.py [SECONDS]: start every program of Start > Run, every Control Panel item and every shortcut one after the other in the logged-on session, close it again, and report
every Python traceback and every program that ends at once with an error. Run as root in a throw-away test machine
with  asowner  (see winapps); writes /tmp/every.txt. A console program that prints its usage and ends with 1 is all right. The regular start test opens about ten
programs only: that is how Internet Options stayed broken from release 8 to 12. Afterwards run arguments.py and buttons.py (windows that need something to work on; the buttons inside them)."""
import ast, os, re, subprocess, sys, time
SEC = float(sys.argv[1]) if len(sys.argv) > 1 else 5
SKIP = re.compile(r'hibernate|suspend|logon-cover|greeter|setup-backdrop|session-setup|shutdown|logoff|logout|end-session|end_session|powerbutton|lock|security|poweroff|reboot|games-install|install-games|screensav|setup-wizard|\.scr|sysprep|panel-desktop-handler')


def commands():
    """(name, command) of Start > Run, of every applet of our two Control Panel programs, and of every shortcut that starts a program"""
    for line in open('/usr/share/paneless/startmenu/programs.txt', encoding='utf-8'):
        f = line.rstrip('\n').split('\t')
        if not line.startswith('#') and len(f) > 1 and (len(f) < 3 or not f[2] or os.path.exists(f[2])):
            yield f[0], f[1]
    for prog in ('/usr/local/bin/paneless-cpl2', '/usr/local/bin/paneless-cpl'):
        try:
            for node in ast.walk(ast.parse(open(prog, encoding='utf-8').read())):
                if isinstance(node, ast.Assign) and getattr(node.targets[0], 'id', '') == 'APPLETS' and isinstance(node.value, ast.Dict):
                    for k in node.value.keys:
                        yield 'applet ' + k.value, '%s %s' % (prog, k.value)
        except (OSError, SyntaxError):
            pass
    for top in ('/usr/share/applications', '/usr/local/share/applications', '/usr/share/paneless'):
        for folder, _dirs, files in os.walk(top):
            for n in sorted(files):
                if n.endswith('.desktop'):
                    m = re.search(r'^Exec=(.*)$', open(os.path.join(folder, n), encoding='utf-8', errors='replace').read(), re.M)
                    if m:
                        yield n, re.sub(r'\s*%[a-zA-Z]', '', m.group(1)).replace('%%', '%')


seen, bad = set(), 0
out = open('/tmp/every.txt', 'w')
for name, cmd in commands():
    if cmd in seen or SKIP.search(name + ' ' + cmd):
        continue
    seen.add(cmd)
    t0 = time.time()
    p = subprocess.Popen(['/usr/local/sbin/asowner', cmd], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
    try:
        text, _ = p.communicate(timeout=SEC)
        state = 'ended %d after %.1f s' % (p.returncode, time.time() - t0)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(p.pid, 15)
        except ProcessLookupError:
            pass
        try:
            text, _ = p.communicate(timeout=3)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, 9)
            try:
                text = p.communicate(timeout=3)[0]
            except subprocess.TimeoutExpired:
                text = b''
        state = 'open'
    text = text.decode('utf-8', 'replace')
    wrong = 'Traceback' in text or re.search(r'Gt?dk was imported without|Gtk was imported without', text) is not None or (state.startswith('ended') and p.returncode not in (0, -15, 143) and not cmd.startswith('cmd /c'))
    bad += wrong
    print(('BAD ' if wrong else 'ok  ') + name, '|', cmd, '|', state, file=out, flush=True)
    if wrong:
        print('\n'.join('      ' + x for x in text.strip().splitlines()[-12:]), file=out, flush=True)
print('%d programs, %d bad' % (len(seen), bad), file=out, flush=True)
