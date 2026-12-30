"""The printer icon in the notification area while the user's documents print (explorer.exe: icons 102 and 104, string 516,
menu 207), the "Printers Folder" message when a document cannot be printed (localspl.dll 100, 101), the messages of the
printer itself, and the password a printer asks for.

Replaces system-config-printer-applet with its "Document Print Status" window. That program's own classes for new printers
and driver installation are used unchanged, only their windows are ours. paneless-printwatch starts the original when this one
fails. Nothing runs while there is no document: CUPS says on the system bus when one arrives.

A printer password goes to CUPS over its local socket and, when the user ticks the box, to the user's keyring; nowhere else.
"""
import getpass
import gettext
import os
import re
import socket
import sys
import threading
import time
import traceback
from urllib.parse import unquote, urlsplit

from cplbase import Gtk, Gdk, GLib, GdkPixbuf, SHARE, spawn, log
from gi.repository import Gio
import cupsinfo
import cupsipp
import printadmin as pa

sys.path.append('/usr/share/system-config-printer')
sys.path.append('/usr/local/lib/paneless/popups')
import applet  # noqa: E402  (system-config-printer's; also sets the D-Bus main loop and the translations)
import cups  # noqa: E402
import dbus  # noqa: E402
import popdlg  # noqa: E402
from statereason import StateReason  # noqa: E402

PENDING, HELD, PROCESSING, STOPPED, CANCELED, ABORTED, COMPLETED = range(3, 10)
QUIET = {'other', 'com.apple.print.recoverable', 'connecting-to-device', 'cups-waiting-for-job-completed', 'none', 'paused',
         'moving-to-paused'}
NETWORK = ('socket', 'ipp', 'ipps', 'http', 'https', 'smb', 'lpd', 'dnssd')
ASKED = 'auth-info-required'
ATTRS = ('job-id', 'job-name', 'job-state', 'job-state-reasons', 'job-hold-until', 'job-printer-uri')
# winerror.h 31, for a printer that gives no reason
NO_REASON = 'A device attached to the system is not functioning.'


def one(d, k, default=''):
    v = d.get(k)
    return v[0] if v and v[0] is not None else default


def my_jobs(which='not-completed', limit=0):
    """the user's own documents: those that are not finished, or the last ones that are"""
    g = cupsipp.request(cupsipp.GET_JOBS, cupsipp._attr(0x45, 'printer-uri', 'ipp://localhost/'),
                        cupsipp._attr(0x22, 'my-jobs', '\x01') + cupsipp._attr(0x44, 'which-jobs', which)
                        + (cupsipp._attr(0x21, 'limit', limit) if limit else b'')
                        + cupsipp._wanted(ATTRS), 2, 5)
    out = {}
    for j in g:
        if one(j, 'job-id', 0):
            q = one(j, 'job-printer-uri').rsplit('/', 1)[-1]
            out[one(j, 'job-id')] = {'id': one(j, 'job-id'), 'name': one(j, 'job-name') or 'Document', 'state': one(j, 'job-state', 0),
                                     'why': [r for r in j.get('job-state-reasons', []) if r], 'hold': one(j, 'job-hold-until'),
                                     'queue': unquote(q)}
    return out


def end_state(jid):
    """how a document that is gone ended"""
    try:
        g = cupsipp.request(cupsipp.GET_JOB, cupsipp._attr(0x45, 'job-uri', 'ipp://localhost/jobs/%d' % jid),
                            cupsipp._wanted(('job-state', 'job-state-reasons')), 2, 5)
        return one(g[0], 'job-state', 0) if g else 0
    except (cupsipp.IppError, cupsipp.Unreachable):
        return 0


class NewPrinter(applet.NewPrinterNotification):
    """the balloons for new printers, with our windows behind them"""

    def configure(self, _n, _action, name):
        spawn(cupsinfo.cmd_properties(name))

    def print_test_page(self, _n, _action, name, devid=''):
        def run():
            p = next((p for p in cupsinfo.printers() if p.queue == name), None)
            err = pa.test_page(name, p.name if p else name, p.model if p else '', '')
            if err:
                GLib.idle_add(lambda: popdlg.message(name, 'Test page failed to print.\n\n%s' % err, 'error') and False)
        threading.Thread(target=run, daemon=True).start()

    def find_driver(self, _n, _action, name, devid=''):
        spawn(cupsinfo.cmd_properties(name, 'Advanced'))

    def setup_printer(self, _n, _action, uri, devid=''):
        spawn(cupsinfo.cmd_add())


class PrintWatch:
    def __init__(self, *_):
        self.lock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:                                                 # the same name as the original: never both
            self.lock.bind('\0printer-applet-lock-user-' + getpass.getuser())
        except OSError:
            sys.exit(0)
        self.user = getpass.getuser()
        self.jobs, self.info = {}, {}
        self.busy = self.again = False
        self.last = None                                     # number of the newest finished document
        self.quiet = 0                                       # polls without a document
        self.timer = 0
        self.said, self.boxes, self.asking, self.tried, self.waits, self.since, self.lastmsg, self.printed = {}, {}, {}, set(), {}, {}, {}, set()
        applet.Notify.init(applet.PROGRAM_NAME)
        bus = dbus.SystemBus()
        self.keep = []
        for make in (lambda: NewPrinter(bus, dbus.SessionBus()), lambda: applet.cupshelpers.installdriver.PrinterDriversInstaller(bus)):
            try:                                             # another user's session may have these names, as before
                self.keep.append(make())
            except Exception as e:
                log('printwatch: %s' % e)
        cups.setPasswordCB(lambda _prompt: '')               # never ask on a terminal
        self.icon = Gtk.StatusIcon(visible=False)
        self.icon.set_title('Printers')
        self.icon.connect('button-press-event', self.press)
        self.icon.connect('popup-menu', self.menu)
        self.shown = None
        bus.add_signal_receiver(self.signal, path='/com/redhat/PrinterSpooler', dbus_interface='com.redhat.PrinterSpooler')
        self.signal()

    # ---------------------------------------------------------------- when to look
    def signal(self, *_):
        self.quiet = 0
        if not self.timer:
            self.timer = GLib.timeout_add(200, self.poll)

    def poll(self):
        self.timer = 0
        if self.busy:
            self.again = True
            return False
        self.busy = True
        threading.Thread(target=self.ask, daemon=True).start()
        return False

    @staticmethod
    def look(q):
        a = {}
        try:
            a = cupsipp.printer(q, ('printer-state', 'printer-state-reasons', 'printer-state-message', 'device-uri', 'auth-info-required'))
        except (cupsipp.IppError, cupsipp.Unreachable):
            pass
        return {'state': one(a, 'printer-state', 0), 'why': [r for r in a.get('printer-state-reasons', []) if r],
                'message': one(a, 'printer-state-message'), 'uri': one(a, 'device-uri'), 'name': q.replace('_', ' '),
                'auth': [x for x in a.get(ASKED, []) if x]}

    def ask(self):
        """in a thread: CUPS may be slow to answer"""
        try:
            jobs = my_jobs()
            info = {}
            for q in {j['queue'] for j in jobs.values()}:
                info[q] = self.look(q)
            ended = {i: end_state(i) for i in self.jobs if i not in jobs}
            done = my_jobs('completed', 10)
            if self.last is None:                            # what was printed before we came is not news
                self.last = max(done, default=0)
            for i, j in done.items():                        # printed or given up between two looks
                if i > self.last and i not in self.jobs and i not in jobs:
                    self.jobs[i] = j
                    ended[i] = j['state']
                    if j['queue'] not in info:
                        info[j['queue']] = self.look(j['queue'])
            self.last = max([self.last, *done])
        except (cupsipp.IppError, cupsipp.Unreachable):
            jobs = None
            info = ended = {}
        except Exception:
            traceback.print_exc()
            jobs = None
            info = ended = {}
        GLib.idle_add(self.answer, jobs, info, ended)

    def answer(self, jobs, info, ended):
        self.busy = False
        try:
            if jobs is not None:
                self.take(jobs, info, ended)
        except Exception:
            traceback.print_exc()
        self.quiet = 0 if self.jobs else self.quiet + 1
        if (self.quiet < 5 or self.again) and not self.timer:
            self.again = False
            self.timer = GLib.timeout_add(1000, self.poll)
        return False

    # ---------------------------------------------------------------- what is new
    def take(self, jobs, info, ended):
        old, self.jobs = self.jobs, jobs
        was, self.info = self.info, dict(self.info, **info)
        for q in info:
            m = info[q]['message']
            if re.search(r"unable|can't|cannot|could not|fail|error|not |no |refused", m, re.I) and not re.search('linux|ubuntu', m, re.I):
                self.lastmsg[q] = m.strip()
        for i, state in ended.items():
            j = old[i]
            self.close(i, True)
            if state == ABORTED:
                self.failed(j, True)
            elif state == COMPLETED and i not in self.printed:
                self.printed.add(i)
                self.complete(j)
        for i, j in jobs.items():
            p = info.get(j['queue'], {})
            if j['state'] == HELD and j['hold'] == ASKED:
                self.password(j, p)
            elif self.stuck(j, p, old.get(i), was.get(j['queue'], {})):
                self.failed(j, False)
            elif j['state'] == PROCESSING and i in self.boxes:
                if time.monotonic() - self.since.setdefault(i, time.monotonic()) > 15:
                    self.close(i)                            # CUPS tried again by itself and it prints now
                    self.said.pop(i, None)
            if j['state'] != PROCESSING:
                self.since.pop(i, None)
        self.reasons({j['queue'] for j in jobs.values()}, info)
        self.show()

    @staticmethod
    def stuck(j, p, before, printer_before):
        """did printing this document fail? Pausing a document or the printer is not a failure."""
        if j['state'] == HELD and j['hold'] in ('no-hold', '') and 'resources-are-not-ready' in j['why']:
            return True                                      # ErrorPolicy retry-job: CUPS waits for its next try
        if j['state'] == STOPPED:
            return True
        # ErrorPolicy stop-printer. A printer paused by hand leaves 'job-printing' in the document it was printing.
        return bool(before and before['state'] == PROCESSING and j['state'] == PENDING and p.get('state') == 5
                    and 'printer-stopped' in j['why'] and printer_before.get('state') != 5 and not re.match('paused|' + re.escape(cupsinfo.OFFLINE) + '|' + re.escape(cupsinfo.CLOSED), p.get('message', ''), re.I))

    # ---------------------------------------------------------------- the icon
    def show(self):
        n = len(self.jobs)
        bad = bool(self.boxes) or any(StateReason(q, r).get_level() == StateReason.ERROR for q in {j['queue'] for j in self.jobs.values()}
                                      for r in self.info.get(q, {}).get('why', []) if self.loud(r))
        pic = 'explorer-104-16' if bad else 'explorer-102-16'
        if n and self.shown != pic:
            self.shown = pic
            f = os.path.join(SHARE, 'ico', pic)
            if Gdk.Screen.get_default().get_monitor_scale_factor(0) > 1:   # a file is loaded at twice the size, a pixbuf is blurred
                self.icon.set_from_gicon(Gio.FileIcon.new(Gio.File.new_for_path(f + '@2.png')))
            else:
                self.icon.set_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file(f + '.png'))
        if n:
            self.icon.set_tooltip_text('%d document(s) pending for %s' % (n, self.user))
        self.icon.set_visible(bool(n))

    def press(self, _icon, ev):
        if ev.button == 1 and ev.type == Gdk.EventType._2BUTTON_PRESS:
            self.open()
        return ev.button == 1

    def menu(self, icon, button, when):
        self.pop = Gtk.Menu()                                # explorer.exe menu 207
        it = Gtk.MenuItem.new_with_mnemonic('Open Active _Printers')
        it.connect('activate', lambda *_: self.open())
        self.pop.append(it)
        self.pop.show_all()
        self.pop.popup(None, None, Gtk.StatusIcon.position_menu, icon, button, when)

    def open(self):
        for q in sorted({j['queue'] for j in self.jobs.values()}):
            spawn(cupsinfo.cmd_jobs(q))

    # ---------------------------------------------------------------- a document that does not print
    def failed(self, j, gone):
        i = j['id']
        if i in self.said:
            return
        self.said[i] = time.monotonic()
        p = self.info.get(j['queue'], {})
        port = pa.port_name(p.get('uri', ''))[0] or p.get('name', j['queue'])
        why = self.lastmsg.pop(j['queue'], '') or NO_REASON
        self.boxes[i] = popdlg.message(
            'Printers Folder', 'There was an error found when printing the document "%s" to %s.  %s\nDo you want to retry or cancel the job?'
            % (j['name'], port, why if why.endswith('.') else why + '.'), 'warning', (('Cancel', 'cancel'), ('_Retry', 'retry')), 1,       # the dialog theme module shows them in Windows' order
            on_answer=lambda what: self.decide(j, gone, what), above=True)

    def close(self, i, password=False):
        """the question has been settled elsewhere"""
        for d in (self.boxes.pop(i, None), self.asking.pop(i, None) if password else None):
            if isinstance(d, Gtk.Window):
                d.answered = True
                d.destroy()

    def decide(self, j, gone, what):
        i, q = j['id'], j['queue']
        self.boxes.pop(i, None)
        what = 'cancel' if what == 'close' else what         # as MessageBox: Esc and the close button are Cancel
        if what == 'cancel' and gone:                        # a document CUPS has given up is not in the queue any more
            self.show()
            return
        if what == 'cancel':
            todo = [['cancel', str(i)]]
        else:
            todo = [['lp', '-i', str(i), '-H', 'restart' if gone else 'resume']]
            if self.info.get(q, {}).get('state') == 5:
                todo.insert(0, cupsinfo.cmd_pause(q, False))
        self.said.pop(i, None) if gone or what == 'cancel' else None

        def run():
            err = ''
            for argv in todo:
                err = err or (pa.change(argv) if argv[0] not in ('lp', 'cancel') else cupsinfo.do(argv))
            GLib.idle_add(done, err)

        def done(err):
            self.said.pop(i, None)
            if err:
                self.said[i] = time.monotonic()
                popdlg.message('Printers Folder', err, 'error', above=True)
            self.signal()
            return False
        threading.Thread(target=run, daemon=True).start()

    # ---------------------------------------------------------------- what the printer says
    @staticmethod
    def loud(r):
        s = StateReason('', r)
        return s.get_level() >= StateReason.WARNING and s.get_reason() not in QUIET and not r.startswith('cups-remote-')

    def reasons(self, queues, info):
        now = set()
        for q in queues:
            why = info.get(q, {}).get('why', [])
            # the socket and ipp backends drop the reason after the first refusal and only keep a sentence
            lost = info.get(q, {}).get('state') == 4 and re.search('may not exist|unavailable|not responding|unable to (connect|locate)',
                                                                  info[q]['message'], re.I)
            if 'connecting-to-device' in why or lost:        # normal for a moment, not for a minute
                if time.monotonic() - self.waits.setdefault(q, time.monotonic()) > 60:
                    now.add((q, 'connecting-to-device'))
            else:
                self.waits.pop(q, None)
            now |= {(q, r) for r in why if self.loud(r)}
        for k in [k for k in self.said if isinstance(k, tuple) and k not in now]:
            n = self.said.pop(k)
            try:
                n.close()
            except GLib.Error:
                pass
        for q, r in now - {k for k in self.said if isinstance(k, tuple)}:
            title, text = StateReason(info[q]['name'], r).get_description()
            self.said[(q, r)] = self.balloon(title, text)

    def complete(self, j):
        """only for a printer elsewhere, as the original does: one on this desk can be heard"""
        if self.info.get(j['queue'], {}).get('uri', '').split(':')[0] in NETWORK:
            tr = lambda s: gettext.dgettext('system-config-printer', s)
            self.balloon(tr('Document printed'), tr("Document `%s' has been sent to `%s' for printing.") % (j['name'], j['queue'].replace('_', ' ')))

    def balloon(self, title, text):
        n = applet.Notify.Notification.new(title, text, 'printer')
        try:
            n.show()
        except GLib.Error as e:
            log('printwatch: %s' % e)
        return n

    # ---------------------------------------------------------------- a printer that wants a password
    def password(self, j, p):
        i = j['id']
        if i in self.asking:
            return
        need = p.get('auth') or ['username', 'password']
        if need == ['none']:
            return
        self.asking[i] = True
        if need == ['negotiate']:                            # a ticket of the network, nothing to type
            if i not in self.tried:
                self.tried.add(i)
                self.send(i, [''], None)
            return
        site = self.site(p)
        first = i not in self.tried
        self.tried.add(i)

        def run():
            known = keyring_get(site) if first and site and 'password' in need else None
            GLib.idle_add(found, known)

        def found(known):
            if known:
                self.send(i, [{'username': known[0], 'password': known[1]}.get(f, '') for f in need], None)
            else:
                self.box(j, p, need, site)
            return False
        threading.Thread(target=run, daemon=True).start()

    @staticmethod
    def site(p):
        u = urlsplit(p.get('uri', ''))
        try:
            return {'server': u.hostname.lower(), 'protocol': u.scheme, 'object': u.path} if u.hostname else None
        except ValueError:
            return None

    def box(self, j, p, need, site):
        """wininet.dll dialog 124, as for network folders"""
        d = popdlg.Dialog('Enter Network Password', 264, 136, None, icon='dialog-password', above=True)
        d.icon('dialog-password', 15, 12)
        d.text(42, 13, 216, 15, 'Please type your user name and password.')
        d.text(42, 31, 39, 8, 'Printer:')
        t = d.text(89, 31, 168, 16, p.get('name', j['queue']))
        t.set_tooltip_text(j['name'])
        fields, y = [], 49
        names = {'username': '_User Name', 'password': '_Password', 'domain': '_Domain'}
        for f in need[:3]:
            e = Gtk.Entry(activates_default=True)
            if f not in ('username', 'domain'):
                e.set_visibility(False)
                e.set_input_purpose(Gtk.InputPurpose.PASSWORD)
            if f == 'username':
                e.set_text(self.user)
            d.text(42, y + 2, 44, 9, names.get(f, f), e)
            d.put(e, 89, y - 2, 140, 14)
            fields.append(e)
            y += 18
        keep = d.check(42, 100, 200, 10, '_Save this password in your password list') if site and 'password' in need else None

        def ok():
            d.on_answer = None
            values = [e.get_text() for e in fields]
            save = keep is not None and keep.get_active()
            d.answer('ok')
            self.send(j['id'], values, (site, values[need.index('username')] if 'username' in need else '',
                                        values[need.index('password')]) if save else None)
        d.button(143, 115, 50, 14, 'OK', 'ok', default=True, action=ok)
        d.button(207, 115, 50, 14, 'Cancel', 'cancel')
        d.on_answer = lambda _w: self.asking.update({j['id']: True})      # it stays in the queue, held, and is not asked about again
        d.popup()
        self.asking[j['id']] = d
        next((e for e in fields if not e.get_text()), fields[-1]).grab_focus()

    def send(self, i, values, save):
        def run():
            err = ''
            try:
                cups.Connection().authenticateJob(i, values)
                if save:
                    keyring_put(*save)
            except cups.IPPError as e:
                err = e.args[1]
            except RuntimeError:
                err = 'The print spooler service is not running.'
            GLib.idle_add(done, err)

        def done(err):
            if err:
                popdlg.message('Printers Folder', err, 'error', above=True)
            GLib.timeout_add(1500, lambda: self.asking.pop(i, None) and False)       # a wrong password: CUPS holds it again
            self.signal()
            return False
        threading.Thread(target=run, daemon=True).start()


# -------------------------------------------------------------------------- the user's password list
def _secret():
    import gi
    gi.require_version('Secret', '1')
    from gi.repository import Secret
    t = Secret.SchemaAttributeType.STRING
    return Secret, Secret.Schema.new('org.system.config.printer.store', Secret.SchemaFlags.DONT_MATCH_NAME,
                                     {k: t for k in ('user', 'server', 'protocol', 'object')})


def keyring_get(site):
    """(user, password) or None"""
    try:
        S, schema = _secret()
        for it in S.password_search_sync(schema, site, S.SearchFlags.LOAD_SECRETS | S.SearchFlags.UNLOCK, None):
            v = it.retrieve_secret_sync(None)
            if v:
                return it.get_attributes().get('user', ''), v.get_text()
    except Exception as e:
        log('printwatch: password list: %s' % type(e).__name__)
    return None


def keyring_put(site, user, password):
    try:
        S, schema = _secret()
        S.password_clear_sync(schema, site, None)
        S.password_store_sync(schema, dict(site, user=user), S.COLLECTION_DEFAULT, '%s@%s (%s)' % (user, site['server'], site['protocol']),
                              password, None)
    except Exception as e:
        log('printwatch: password list: %s' % type(e).__name__)
