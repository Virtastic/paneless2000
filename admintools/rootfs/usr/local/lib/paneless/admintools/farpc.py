"""Another computer in Computer Management: what can really be done with it from here is to send it a message and to shut it down or restart it
(System Properties > Advanced > Startup and Recovery > Shut Down; windows from cmprops.dll).  Everything else says <unavailable>, the original's own word.

The order goes over the network as Windows 2000 sends it (InitiateSystemShutdown, by Samba's "net rpc shutdown"), with the name and password of somebody who
has the right "Force shutdown from a remote system" on that computer.  In a domain the logon's own ticket is tried first."""
import os
import re
import subprocess
import sys

import tpl
import w2kui

sys.path.append('/usr/lib/paneless/cpl2')
TITLE = 'Shut Down'
WAIT = 30                                                                       # seconds that the other computer's users have


def order(host, restart, force, who, password):
    """-> (done, 'password' | text)"""
    cmd = ['net', 'rpc', 'shutdown', '-S', host, '-t', str(WAIT)] + ['-r'] * restart + ['-f'] * force
    feed = None
    if who is None:
        cmd += ['--use-kerberos=required', '--use-krb5-ccache=' + os.environ.get('KRB5CCNAME', 'FILE:/tmp/krb5cc_%d' % os.getuid())]
    else:
        dom, _, name = who.rpartition('\\')
        feed = 'username = %s\npassword = %s\n' % (name, password) + ('domain = %s\n' % dom if dom else '')
        cmd += ['-A', '/dev/stdin']                                             # never on the command line
    try:
        p = subprocess.run(cmd, input=feed, stdin=None if feed is not None else subprocess.DEVNULL, capture_output=True, text=True, timeout=40,
                           env={**os.environ, 'LC_ALL': 'C'})
    except (OSError, subprocess.SubprocessError):
        return False, 'The RPC server is unavailable.'
    said = p.stdout + p.stderr
    if p.returncode == 0 and 'fail' not in said.lower():
        return True, ''
    if re.search('LOGON_FAILURE|WRONG_PASSWORD|NO_SUCH_USER|NO_LOGON|ACCOUNT_', said):
        return False, 'password'
    if re.search('ACCESS_DENIED|PRIVILEGE_NOT_HELD', said):
        return False, 'Access is denied.'
    if re.search('BAD_NETWORK|HOST_UNREACHABLE|CONNECTION_REFUSED|IO_TIMEOUT|could not connect|UNSUCCESSFUL', said, re.I):
        return False, 'The network path was not found.'
    print(said.strip(), file=sys.stderr)
    return False, 'The RPC server is unavailable.'


def do(call, *args):
    from gi.repository import GLib
    out, loop = [], GLib.MainLoop()
    w2kui.bg(call, lambda r: (out.append(r if isinstance(r, tuple) else (False, str(r))), loop.quit()), *args)
    loop.run()
    return out[0]


def ticket():
    return subprocess.run(['klist', '-s'], stdin=subprocess.DEVNULL, capture_output=True).returncode == 0 if os.path.exists('/usr/bin/klist') else False


def shut_down(win, host):
    """dialog 109"""
    d = tpl.dlg(win, 'cmprops', 109)
    p = d.page
    d.get_style_context().add_class('paneless-no-letter-keys')
    p.sensitive(1017, False)                                                    # nobody can be logged off from here
    p.check(1019, True)
    p.check(1024, True)
    d.show_all()
    who = None
    while d.run() == tpl.OK:
        restart, force = p.check(1005), p.check(1023)
        inside = d.get_child()
        inside.set_sensitive(False)
        ok, err = do(order, host, restart, force, None, None) if ticket() else (False, 'password')
        again = False
        while not ok and err == 'password':
            got = credentials(d, host, who, again)
            if got is None:
                err = ''
                break
            who, again = got[0], True
            ok, err = do(order, host, restart, force, *got)
        inside.set_sensitive(True)
        if ok:
            break
        if err:
            w2kui.msgbox(d, '%s\n\n\\\\%s' % (err, host), TITLE, 'error')
    d.destroy()


def credentials(parent, host, who, again):
    """Connect As (netplwiz.dll 124) for this computer -> (name, password) or None"""
    d = tpl.dlg(parent, 'netplwiz', 124)
    p = d.page
    d.get_style_context().add_class('paneless-no-letter-keys')
    p.hide(1011)
    p.text(4509, ('Incorrect password or unknown username for:\n\\\\%s' if again else
                  'Enter the user name and password of someone who may shut down \\\\%s.') % host)
    p.text(1010, who or '')
    d.show_all()
    p.w[1013 if who else 1010].grab_focus()
    out = (p.text(1010).strip(), p.text(1013)) if d.run() == tpl.OK else None
    d.destroy()
    return out if out and out[0] else None


def recovery(win, host):
    """dialog 104 of the other computer: its settings cannot be read from here"""
    d = tpl.dlg(win, 'cmprops', 104)
    p = d.page
    for c in (300, 301, 302, 303, 603, 604, 605, 606, 607, 608, 609):
        p.sensitive(c, False)
    p.on(1005, 'clicked', lambda *_: shut_down(d, host))
    d.show_all()
    d.run()
    d.destroy()


def properties(win, host):
    from cplbase import cpl
    from w2kdlg import add_page, fit_sheet
    s = cpl.Sheet('Computer Management (%s) Properties' % host, 'computer', parent=win, apply_cb=lambda: True)
    g, a = tpl.DlgPage('cmprops', 101), tpl.DlgPage('cmprops', 107)
    g.icon(51, 'sysdm-computer', 'img')
    g.hide(203)                                                                 # the moving picture "Connecting to Windows Management..."
    for i, n in ((17, 7), (20, 8), (40, 9)):
        a.icon(i, 'sysdm-%d-32' % n)
    a.on(50, 'clicked', lambda *_: recovery(s, host))
    add_page(s, g)
    add_page(s, a)
    fit_sheet(s)
    s.show_all()
    s.present()
