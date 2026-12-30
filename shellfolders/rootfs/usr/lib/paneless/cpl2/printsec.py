"""The Security page of a printer over CUPS: its list of who may (or may not) print, and a policy of its own for "Manage Documents".

CUPS knows one list for a printer, either of the people who may print or of those who may not. Names count only when they are proven, so a
printer that is not for Everyone gets the policy "authenticated": programs on this computer pass without a question (the kernel says who they
are), other computers are asked for a user name and password. "Manage Printers" belongs to the administrators: CUPS has nothing finer."""
import json
import re

from cplbase import Gtk, message
import aclui
import cupsipp
import printadmin as pa
from aclui import EVERYONE, AclPage, Entry

HELPER, CONF = '/usr/local/libexec/paneless-print-helper', '/etc/cups/cupsd.conf'
PRINT, PRINTERS, DOCUMENTS = 1, 2, 4
RIGHTS = [('Print', PRINT), ('Manage Printers', PRINTERS), ('Manage Documents', DOCUMENTS)]
ADMINS, OWNER = 'group:sudo', 'CREATOR OWNER'
SYSTEM = ('root', '@sudo', '@lpadmin')                       # what "Administrators" is in a list of CUPS
MIXED = ('A printer can either be refused to some people or be open to some people only.\n\nTo refuse it to some, let Everyone print and deny it '
         'to them. To open it to some only, remove Everyone and all denials.')
who = lambda n: 'group:' + n[1:] if n.startswith('@') else 'user:' + n
cups = lambda w: ('@' if w.startswith('group:') else '') + w.partition(':')[2]


def policy(queue):
    return 'paneless-' + queue.encode().hex()


def managers(queue):
    """who may manage other people's documents here, as CUPS writes them"""
    try:
        with open(CONF) as f:
            conf = f.read()
    except OSError:
        conf = cupsipp.config() or ''
    b = re.search(r'^<Policy %s>\n(.*?)^</Policy>' % re.escape(policy(queue)), conf, re.M | re.S)
    m = b and re.search(r'Require user @OWNER @SYSTEM (.*)$', b.group(1), re.M)
    return m.group(1).split() if m else []


class State:
    """what CUPS has now"""

    def __init__(self, queue):
        at = cupsipp.printer(queue, ('requesting-user-name-allowed', 'requesting-user-name-denied', 'printer-op-policy', 'auth-info-required'))
        real = lambda k: [n for n in at.get(k, []) if n and n not in ('all', 'none')]
        self.allowed, self.denied = real('requesting-user-name-allowed'), real('requesting-user-name-denied')
        self.policy = (at.get('printer-op-policy') or ['default'])[0]
        self.managers = managers(queue) if self.policy == policy(queue) else []
        self.ticket = 'negotiate' in at.get('auth-info-required', [])      # a printer of the domain needs the sender's name in any case

    def entries(self):
        out = [Entry(ADMINS, PRINT | PRINTERS | DOCUMENTS, fixed=True), Entry(OWNER, DOCUMENTS, fixed=True)]
        if not self.allowed:
            out.append(Entry(EVERYONE, PRINT))
        rest = {}
        for names, field, bit in ((self.allowed, 'allow', PRINT), (self.denied, 'deny', PRINT), (self.managers, 'allow', DOCUMENTS)):
            for n in names:
                if n not in SYSTEM:
                    e = rest.setdefault(n, Entry(who(n)))
                    setattr(e, field, getattr(e, field) | bit)
        return out + list(rest.values())


class SecurityPage(AclPage):
    def __init__(self, state, changed):
        super().__init__(RIGHTS, state.entries(), PRINT, changed, keep=lambda e: e.fixed,
                         limit=lambda e: PRINTERS | (DOCUMENTS if e.who == EVERYONE else 0))
        self.get_style_context().add_class('paneless-dlgpage')
        more = self.outer[1005]                                 # Advanced...: CUPS has no owner, no auditing and no finer rights
        more.set_no_show_all(False)
        more.show()
        more.set_sensitive(False)

    def show_entry(self, *_):
        super().show_entry()
        e = self.current()
        for row, (_t, bits) in zip(self.rstore, self.rights):
            if bits != PRINT or e is not None and e.who == EVERYONE:         # CUPS can only refuse printing, and only to somebody
                row[4] = False

    def add_people(self):
        have = {e.who for e in self.entries}
        new = [w for w in aclui.pick(self.get_toplevel(), domain=False) if w not in have]
        if new:
            self.entries += [Entry(w, PRINT) for w in new]
            self.fill(len(self.entries) - 1)
            self.changed()

    def wanted(self):
        """-> (allowed, denied, managers) for CUPS, or None when it cannot keep this"""
        rest = [e for e in self.entries if not e.fixed and e.who != EVERYONE]
        every = any(e.who == EVERYONE and e.allow & PRINT for e in self.entries)
        allowed, denied = ([cups(e.who) for e in rest if getattr(e, f) & PRINT] for f in ('allow', 'deny'))
        docs = sorted(cups(e.who) for e in rest if e.allow & DOCUMENTS)
        if not every and denied:
            return None
        return ([] if every else list(SYSTEM) + allowed), denied, docs


def ask_helper(request):
    """-> error text, '' = done, None = the password question was closed"""
    r = pa._call(['/usr/bin/pkexec', HELPER], 400, json.dumps(request))
    if r.returncode in (126, 127):
        return None
    return (r.stderr.strip() or 'The operation could not be completed.') if r.returncode else ''


def save(queue, old, new):
    """-> error text, '' = done, None = the password question was closed (then nothing was changed)"""
    allowed, denied, docs = new
    restricted = bool(allowed or denied)
    proven = restricted or old.ticket
    if docs != sorted(old.managers) or docs and restricted != bool(old.allowed or old.denied):
        err = ask_helper({'queue': queue, 'managers': [who(n) for n in docs], 'proven': proven})
        if err != '':
            return err
        args = []
    elif docs or old.policy not in ('default', 'authenticated'):               # a policy somebody chose by hand stays
        args = []
    else:
        args = ['-o', 'printer-op-policy=' + ('authenticated' if proven else 'default')]
    names = 'allow:' + ','.join(allowed) if allowed else 'deny:' + ','.join(denied) if denied else 'allow:all'
    return pa.set_printer(queue, ['-u', names] + args)


def refuse(parent):
    message(parent, MIXED, Gtk.MessageType.ERROR, title='Security')
