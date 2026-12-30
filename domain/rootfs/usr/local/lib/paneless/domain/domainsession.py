#!/usr/bin/python3
"""What a logon to the domain brings with it. Everything runs as the user who logged on, with the user's Kerberos ticket, never as root:

  --before    (Xsession.d, before the desktop) ask the domain for the user's own record; the password expires within 14 days: Winlogon's question
  --desktop   (autostart) connect the home folder that the domain names (H: = \\\\server\\home\\ann), then run the logon script

The logon script is a .bat or .cmd of the domain controller's NETLOGON folder. It is fetched with Kerberos and signed packets from the controller
that winbind has proven to be one (w2kdomain.controller), so that neither somebody between the two computers nor another computer of the domain
can put another one in its place, and our Command Prompt's own language runs it: no shell of the system reads it.
Without a ticket (the domain was not there at the logon) nothing of this happens."""
import calendar
import json
import os
import re
import shutil
import subprocess
import sys
import time

sys.dont_write_bytecode = True
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
import w2kdomain  # noqa: E402

NOTE = os.path.join(os.environ.get('XDG_RUNTIME_DIR') or '/nonexistent', 'paneless-domain.json')          # for this logon only; cmdlang reads it too
HOME = os.path.join(os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config'), 'paneless', 'domain-home.json')
WARN = 14                                                       # days; Windows 2000 without a policy
WAIT = 60                                                       # seconds for an answer
SCRIPT = 600                                                    # seconds a logon script may take
WANTED = ('scriptPath', 'homeDirectory', 'homeDrive', 'msDS-UserPasswordExpiryTimeComputed')


def log(text):
    subprocess.run(['logger', '-t', 'Userenv', '--', text], check=False)


def record():
    """what the domain says about this user"""
    d, tkt = w2kdomain.member(), w2kdomain.ticket()
    dom, user = w2kdomain.split(w2kdomain.me())
    if not d or not tkt or dom != d['domain']:                 # somebody of a trusted domain: that domain's record is not ours to ask for
        return {}
    dc = w2kdomain.controller(d)
    if not dc:
        return {}
    said = {'logonserver': '\\\\' + dc.split('.')[0].upper(), 'dc': dc}
    for entry in w2kdomain.directory('(&(objectClass=user)(sAMAccountName=%s))' % w2kdomain.quoted(user), WANTED, dc)[:1]:
        said.update({k: v[0] for k, v in entry.items()})
    return said


def days_left(v):
    """100 nanoseconds since 1601 -> days until midnight of that day; None: never"""
    try:
        t = int(v) // 10000000 - 11644473600
    except (TypeError, ValueError):
        return None
    if not 0 < t < 253402300800:
        return None
    day = lambda x: calendar.timegm(time.localtime(x)[:3] + (0, 0, 0)) // 86400
    return day(t) - day(time.time())


# ------------------------------------------------------------------ before the desktop
def warn(left):
    sys.path[:0] = ['/usr/local/lib/paneless/security']
    import importlib.util

    import changepw
    import w2k
    from w2k import Gdk, GLib, Gtk
    # size, letters and buttons of the logon screen: no settings program of the desktop runs yet
    spec = importlib.util.spec_from_file_location('paneless_greeter', '/usr/share/paneless-greeter/paneless-greeter.py')
    greeter = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(greeter)
    conf = greeter.load_conf(greeter.CONFIG)
    greeter.apply_settings(conf, greeter.choose_scale(conf))
    css = Gtk.CssProvider()
    css.load_from_path('/usr/share/themes/PANELESS/gtk-3.0/paneless-combos.css')
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)

    def answer(i):
        GLib.source_remove(clock)
        if i == 0:
            changepw.ChangePasswordDialog(on_close=lambda _c: Gtk.main_quit())
        else:
            Gtk.main_quit()

    def late():
        box.buttons[1].clicked()
        return True
    clock = GLib.timeout_add_seconds(WAIT, late)
    Gdk.Screen.get_default().get_root_window().set_background_rgba(Gdk.RGBA(*w2k.DESKTOP, 1))
    box = w2k.message_box(None, 'Logon Message', 'Your password expires today.  Do you want to change it now?' if left <= 0 else       # 1504, 1503
                          'Your password will expire in %d days.  Do you want to change it now?' % left, icon='warning', buttons=('_Yes', '_No'),
                          on_done=answer, winlogon=True)
    Gtk.main()


def before():
    said = record()
    fd = os.open(NOTE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'w') as f:
        json.dump(said, f)
    left = days_left(said.get('msDS-UserPasswordExpiryTimeComputed'))
    days = w2kdomain.policy().get('warn', WARN)
    if left is not None and left <= days:
        warn(left)


# ------------------------------------------------------------------ on the desktop
def home(said):
    """My Computer: "ann on 'eyrie' (H:)". A letter that the user gave to something else stays with that."""
    sys.path[:0] = ['/usr/lib/paneless/cpl2', '/usr/lib/paneless-explorer']
    import netdrives as ND
    old = w2kdomain._json(HOME)
    letter, folder = said.get('homeDrive', '')[:1].upper(), said.get('homeDirectory', '')
    uri = None
    if re.fullmatch('[D-Z]', letter) and folder.startswith('\\\\'):
        import netdrive
        uri = netdrive.to_uri(folder)
    c = ND.load()
    if old and (old.get('letter'), old.get('uri')) != (letter, uri):          # the domain names another folder now, or none
        c['drives'] = [x for x in c['drives'] if (x['letter'], x['uri']) != (old.get('letter'), old.get('uri'))]
        ND.save(c)
        drop(HOME)
    if not uri:
        return
    if any(x['letter'] == letter and x['uri'] != uri for x in c['drives']):
        return log('The home folder %s was not connected: %s: is in use.' % (folder, letter))
    trouble = netdrive.mount(None, uri, quiet=True)
    if trouble is not None:
        return log('The home folder %s could not be connected: %s' % (folder, trouble))
    c['drives'] = [x for x in c['drives'] if x['letter'] != letter] + [{'letter': letter, 'uri': uri, 'user': '', 'reconnect': False}]
    ND.save(c)
    os.makedirs(os.path.dirname(HOME), exist_ok=True)
    with open(HOME, 'w') as f:
        json.dump({'letter': letter, 'uri': uri}, f)


def drop(path):
    try:
        os.unlink(path)
    except FileNotFoundError:
        pass


def script(said):
    name = said.get('scriptPath', '').strip().replace('/', '\\').lstrip('\\')
    if not name:
        return
    if not re.fullmatch(r'[\w !#$%&()+,.=@\[\]^{}~\\-]+\.(bat|cmd)', name, re.I) or '..' in name:
        return log('The logon script %s was not run: only batch files (.bat, .cmd) of the domain controller can be run.' % name)
    tkt, own = w2kdomain.ticket(), os.path.join(os.environ['XDG_RUNTIME_DIR'], 'paneless-netlogon')
    if not tkt:
        return
    shutil.rmtree(own, ignore_errors=True)
    os.mkdir(own, 0o700)
    try:
        here = os.path.join(own, name.rpartition('\\')[2])
        p = w2kdomain.samba(['smbclient', '//%s/netlogon' % said['dc'], '-c', 'get "%s" "%s"' % (name, here)], tkt, 60)
        if not os.path.isfile(here) or os.path.getsize(here) > 1 << 20:
            return log('The logon script %s could not be read: %s' % (name, (p.stdout + p.stderr).strip()[-300:] if p else 'no answer'))
        # its folder is the user's; it runs without a window, as Windows 2000 does it
        r = subprocess.run(['/usr/local/lib/paneless/cmd/cmdlang', '--run', here], cwd=os.path.expanduser('~'), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, timeout=SCRIPT, start_new_session=True)
        log('The logon script %s was run (%d).' % (name, r.returncode))
    except subprocess.TimeoutExpired:
        log('The logon script %s was stopped after %d minutes.' % (name, SCRIPT // 60))
    finally:
        shutil.rmtree(own, ignore_errors=True)


def desktop():
    said = w2kdomain._json(NOTE)
    for step in (home, script):
        try:
            step(said)
        except Exception as e:                                  # neither may keep the other from running
            log('%s: %s: %s' % (step.__name__, type(e).__name__, e))


if __name__ == '__main__':
    {'--before': before, '--desktop': desktop}[sys.argv[1]]()
