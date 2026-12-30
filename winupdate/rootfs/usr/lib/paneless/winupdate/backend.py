# PANELESS Windows Update - where updates come from and how they are installed. No threads: D-Bus calls and
# helper programs run asynchronously on the GTK main loop.
#   apt        PackageKit's system service installs (it keeps running when this window closes, so dpkg is
#              never interrupted); aptinfo describes the updates
#   the rest   "sources" (snap, Flatpak, firmware) and "helper" (as administrator: Outlook Express, repair)
import glob, gzip, json, os, re, signal, time
import paneless_release, svcpack
from gi.repository import Gio, GLib
import group
from group import Update, size_text

HERE = os.path.dirname(os.path.abspath(__file__))
APTINFO = os.environ.get('PANELESS_WU_APTINFO', HERE + '/aptinfo')        # the tests put their own here
SOURCES = os.environ.get('PANELESS_WU_SOURCES', HERE + '/sources')
HELPER = os.environ.get('PANELESS_WU_HELPER', HERE + '/helper')
PKEXEC = [] if os.environ.get('PANELESS_WU_HELPER') else ['pkexec']
APTLOG = os.environ.get('PANELESS_WU_APTLOG', '/var/log/apt/history.log')
DATA = os.path.join(GLib.get_user_data_dir(), 'paneless', 'winupdate')
CONF = os.path.join(GLib.get_user_config_dir(), 'paneless', 'winupdate.json')
SPLIST = os.environ.get('PANELESS_WU_SPLIST', '/var/lib/paneless/update/installed.json')      # the service packs on this computer, written by their Setup
WIZARD = '/usr/lib/paneless/update/setup'
LOCKS = os.environ.get('PANELESS_WU_LOCKS', '/var/lib/dpkg/lock-frontend:/var/lib/dpkg/lock').split(':')

PKN, PKP, PKT = 'org.freedesktop.PackageKit', '/org/freedesktop/PackageKit', 'org.freedesktop.PackageKit.Transaction'
SIMULATE, TRUSTED = 1 << 2, 1 << 1
E_NONET, E_DOWNLOAD, E_DEPS, E_CANCEL, E_LOCK, E_NOTHING, E_SPACE, E_AUTH, E_CONFIG, E_INSTALL, E_SOURCES, E_UNFINISHED, E_LOCKREQ = 2, 10, 13, 17, 26, 27, 46, 48, 56, 58, 64, 66, 67
READFIRST = ('Save your work and close all programs before you start.', 'Service packs must be installed separately from all other updates. After the download, the Setup Wizard of the service pack opens and guides you through the installation.',
             'On a portable computer, connect the power adapter. Do not turn off your computer while Setup is updating it.', 'Setup can archive the files that it replaces. You can then remove the service pack later with Add/Remove Programs in Control Panel.')

NONET = ('Windows Update cannot connect to the Internet', 'Windows Update could not reach the update servers. Make sure that this computer is connected to the Internet, and then try again.\n\n'
         'To check your connection, open Network and Dial-up Connections in Control Panel.', '0x80072EE7')
BUSY = 'Another program (%s) is installing or removing software on this computer. Only one program can do this at a time.\n\nWait until it has finished, and then click Retry.'
WHO = {'unattended-upgr': 'Automatic Updates', 'packagekitd': 'Windows Update', 'aptd': 'Add/Remove Programs', 'synaptic': 'Synaptic', 'apt': 'Command Prompt', 'apt-get': 'Command Prompt', 'aptitude': 'Command Prompt', 'dpkg': 'Command Prompt'}


def make():
    return Backend()


def lock_owner():
    """name of the program that holds dpkg's lock, or ''. The lock files are readable only by root, but the
    kernel lists the locks for everyone."""
    want, held = {}, {}
    for k, f in enumerate(LOCKS):           # lock-frontend first: its owner is the program, the other one belongs to its dpkg
        try:
            want[os.stat(f).st_ino] = k
        except OSError:
            pass
    try:
        for l in open('/proc/locks'):
            f = l.split()
            if '->' not in f and f[3] == 'WRITE' and int(f[5].split(':')[-1]) in want:
                try:
                    c = open('/proc/%s/comm' % f[4]).read().strip()
                except OSError:
                    c = ''
                held[want[int(f[5].split(':')[-1])]] = WHO.get(c, c or 'another program')
    except (OSError, ValueError, IndexError):
        pass
    return held[min(held)] if held else ''


def running(own):
    return ('Windows is still installing updates' if own in ('Windows Update', 'Automatic Updates') else 'Windows Update is busy', '%s is installing or removing software on this computer right now. Do not turn off your computer.\n\nWait until it has finished, and then try again.' % (own[:1].upper() + own[1:]), '0x80240016')


class Child:
    """helper program: each(line) while it runs, done(exit code, all output, errors) at the end"""
    def __init__(self, argv, done, each=None, talk=False):
        self.done, self.each, self.dead, self.talk = done, each, False, talk
        try:
            self.p = Gio.Subprocess.new(argv, Gio.SubprocessFlags.STDOUT_PIPE | (Gio.SubprocessFlags.STDERR_PIPE if not each else Gio.SubprocessFlags.NONE) | (Gio.SubprocessFlags.STDIN_PIPE if talk else Gio.SubprocessFlags.NONE))
        except GLib.Error as e:
            m = e.message; GLib.idle_add(lambda: done(127, '', m) and False)
            return
        if each:
            self.lines = []; self.s = Gio.DataInputStream.new(self.p.get_stdout_pipe()); self.read()
        else:
            self.p.communicate_utf8_async(None, None, self.end)

    def read(self):
        self.s.read_line_async(GLib.PRIORITY_DEFAULT, None, self.line)

    def line(self, s, res):
        try:
            l, _ = s.read_line_finish_utf8(res)
        except GLib.Error:
            l = None
        if l is None:
            self.p.wait_async(None, lambda p, r: (p.wait_finish(r), self.dead or self.done(p.get_exit_status() if p.get_if_exited() else -1, '\n'.join(self.lines), '')))
            return
        self.lines.append(l)
        if not self.dead:
            self.each(l)
        self.read()

    def end(self, p, res):
        try:
            _, out, err = p.communicate_utf8_finish(res)
        except GLib.Error as e:
            out, err = '', e.message
        if not self.dead:
            self.done(p.get_exit_status() if p.get_if_exited() else -1, out or '', err or '')

    def stop(self):
        """for reading programs only"""
        self.dead = True
        if hasattr(self, 'p'):
            self.p.force_exit()

    def answer(self, t):
        i = self.p.get_stdin_pipe(); i.write_bytes(GLib.Bytes.new((t + "\n").encode()), None); i.flush(None)

    def term(self):
        self.p.send_signal(signal.SIGTERM)


class Transaction:
    """one PackageKit transaction. on(kind, *args): package/detail/eula/props; done(exit, error code, text)"""
    def __init__(self, bus, method, args, done, on=None):
        self.bus, self.done, self.on = bus, done, on or (lambda *a: None); self.err = (0, ''); self.path = None; self.ended = False; self.ids = []; self.props = {}; self.asked = False
        self.method, self.args = method, args
        bus.call(PKN, PKP, PKN, 'CreateTransaction', None, GLib.VariantType('(o)'), 0, 30000, None, self.created)

    def created(self, bus, res):
        try:
            self.path = bus.call_finish(res).unpack()[0]
        except GLib.Error as e:
            return self.end(2, 0, 'service: ' + e.message)
        sub = lambda i, m, cb: self.ids.append(bus.signal_subscribe(PKN, i, m, self.path, None, 0, cb))
        sub(PKT, None, lambda c, s, p, i, n, v: self.signal(n, v.unpack())); sub('org.freedesktop.DBus.Properties', 'PropertiesChanged', lambda c, s, p, i, n, v: self.changed(v.unpack()[1]))
        self.ids.append(bus.signal_subscribe('org.freedesktop.DBus', 'org.freedesktop.DBus', 'NameOwnerChanged', None, PKN, 0, lambda c, s, p, i, n, v: v.unpack()[2] or self.end(2, 0, 'service: PackageKit stopped')))
        hints = ['locale=C.UTF-8', 'background=false', 'interactive=true']
        bus.call(PKN, self.path, PKT, 'SetHints', GLib.Variant('(as)', (hints,)), None, 0, -1, None, None)
        bus.call(PKN, self.path, PKT, self.method, self.args, None, 0, GLib.MAXINT32, None, self.called)

    def called(self, bus, res):
        try:
            bus.call_finish(res)
        except GLib.Error as e:
            t = e.message; self.end(2, E_AUTH if 'auth' in t.lower() or 'RefusedByPolicy' in t else 0, t)

    def signal(self, n, v):
        if n == 'ErrorCode':
            self.err = (v[0], v[1])
        elif n == 'Finished':
            self.end(v[0], *self.err)
        elif n == 'Package':
            self.on('package', v[0] & 0xffff, v[1], v[2])
        elif n == 'Packages':
            [self.on('package', x[0] & 0xffff, x[1], x[2]) for x in v[0]]
        elif n == 'UpdateDetail':
            self.on('detail', *v)
        elif n == 'UpdateDetails':
            [self.on('detail', *x) for x in v[0]]
        elif n == 'EulaRequired':
            self.on('eula', *v)
        elif n == 'ItemProgress':
            self.on('item', *v)

    def changed(self, p):
        self.props.update(p); self.on('props', self.props)

    def end(self, code, err=0, text=''):
        if not self.ended:
            self.ended = True; [self.bus.signal_unsubscribe(i) for i in self.ids]; self.done(code, err, text)

    def cancel(self):
        """PackageKit refuses this once dpkg works; then the installation simply goes on"""
        self.asked = True
        if self.path and not self.ended:
            self.bus.call(PKN, self.path, PKT, 'Cancel', None, None, 0, -1, None, None)


class Backend:
    def __init__(self):
        self.bus = None; self.prefs = {'snap': True, 'flatpak': True, 'firmware': True}; self.work = []; self.runs = 0; self.stopped = False; self.job = None; self.other_rows = None
        try:
            self.prefs.update({k: bool(v) for k, v in json.load(open(CONF)).items() if k in self.prefs})
        except (OSError, ValueError, AttributeError):
            pass

    def save_prefs(self):
        os.makedirs(os.path.dirname(CONF), exist_ok=True)
        with open(CONF, 'w') as f:
            json.dump(self.prefs, f)

    def system(self):
        if self.bus is None:
            self.bus = Gio.bus_get_sync(Gio.BusType.SESSION if os.environ.get('PANELESS_WU_BUS') == 'session' else Gio.BusType.SYSTEM, None)
        return self.bus

    def begin(self, method, args, done, on=None):
        try:
            return Transaction(self.system(), method, args, done, on)
        except GLib.Error as e:
            m = e.message; GLib.idle_add(lambda: done(2, 0, 'service: ' + m) and False)

    # ------------------------------------------------------------------------------------------ scan
    def scan(self, prog, done, quick=False):
        """refresh the lists (0-55 %), read the pending updates (-75 %), ask the other sources (-100 %)"""
        self.stopped = False; self.runs += 1; run = self.runs; self.pct = 0; r = {'updates': [], 'aside': {}, 'info': {}, 'notes': []}; live = lambda: run == self.runs and not self.stopped
        goal = [2]
        def step(n, to):
            self.pct = max(self.pct, n); goal[0] = to
            if live(): prog(self.pct)
        def creep():            # between two reports the number keeps moving, slower and slower
            if not live() or self.pct >= 100:
                return False
            self.pct += (goal[0] - self.pct) * 0.04; prog(self.pct)
            return True
        def fail(t):
            if live(): self.runs += 1; done({'error': t})
        def refresh():
            if lock_owner():
                return fail(running(lock_owner()))
            if not os.environ.get('PANELESS_WU_BUS') and not Gio.NetworkMonitor.get_default().get_network_available():
                return fail(NONET)          # a web site: without a connection there is no page, even if an old list exists
            if self.fresh(3 * 3600 if quick else 60):
                return read()
            def on(kind, *a):
                if kind == 'props' and a[0].get('Percentage', 101) <= 100:
                    step(a[0]['Percentage'] * 0.5, 55)
            def end(code, err, text):
                if not live():
                    return
                if err == E_NONET:
                    fail(NONET)
                elif code == 1:
                    read()
                elif text.startswith('service: '):
                    fail(('Windows Update cannot start', 'The service that installs updates (PackageKit) did not answer. Restart the computer, and then try again.', '0x80070422'))
                elif err in (E_LOCK, E_LOCKREQ) or lock_owner():
                    fail(('Windows Update is busy', BUSY.replace('Retry', 'Try again') % (lock_owner() or 'Automatic Updates'), '0x80240016'))
                else:           # some lists did not load: the others and the old ones still count
                    if Gio.NetworkMonitor.get_default().get_connectivity() in (Gio.NetworkConnectivity.LOCAL,) and not os.environ.get('PANELESS_WU_BUS'):
                        return fail(NONET)
                    self.net_error = ' '.join(text.split())[:300]
                    if re.search(r'resolve|resolving|connect|unreachable|timed out', text, re.I) and not self.fresh(86400):
                        return fail(NONET)
                    r['notes'].append('Some update servers did not answer, so this list may not be complete. Scan again later.'); read()
            self.work = [self.begin('RefreshCache', GLib.Variant('(b)', (False,)), end, on)]
        def read():
            step(56, 76); self.work = [Child([APTINFO], got)]
        def got(rc, out, err):
            if not live():
                return
            try:
                i = json.loads(out)
            except ValueError:
                return fail(('Windows Update cannot read the list of updates', 'The list of installed components could not be read.\n\n' + (err.strip().splitlines() or [''])[-1], '0x80004005'))
            if i.get('error') and not i.get('packages') and not (i.get('interrupted') or i.get('half')):
                return fail(('Windows Update cannot read the list of updates', i['error'], '0x80004005'))
            if lock_owner():                # started meanwhile: half of it would look like a broken installation
                return fail(running(lock_owner()))
            r['info'] = i; r['updates'], r['aside'] = group.group_apt(i); step(77, 99)
            self.work = [Child([SOURCES, 'list'] + [k for k in ('snap', 'flatpak', 'firmware') if self.prefs[k]] + ['oe', 'svcpack'], others)]
        def others(rc, out, err):
            if not live():
                return
            try:
                o = json.loads(out)
            except ValueError:
                o = {'updates': [], 'errors': ['Windows Update could not look for updates for other programs.']}
            for d in o['updates']:
                u = Update(d['id'], d['kind'], d['title'], d['desc'], 'critical' if d.get('security') or d['kind'] == 'svcpack' else 'driver' if d['kind'] == 'firmware' else 'windows', d.get('size', 0), [tuple(x) for x in d['items']], bool(d.get('security')) and d['kind'] != 'firmware', bool(d.get('restart')))
                u.names, u.log, u.eula, u.security = d['names'], d.get('log', ''), d.get('eula', ''), bool(d.get('security'))
                if u.kind == 'svcpack':     # first in the list, never selected by itself
                    u.exclusive, u.release, u.first = True, int(d['names'][0]), list(READFIRST); r['updates'].insert(0, u)
                else: r['updates'].append(u)
            r['notes'] += o['errors']; self.runs += 1; self.pct = 100; prog(100); GLib.timeout_add(150, lambda: done(r) and False)
        GLib.timeout_add(150, creep); step(1, 50); refresh()

    def fresh(self, age):
        t = 0
        for f in ('/var/lib/apt/periodic/update-success-stamp', '/var/lib/apt/lists'):
            try:
                t = max(t, os.stat(f).st_mtime)
            except OSError:
                pass
        return not os.environ.get('PANELESS_WU_BUS') and time.time() - t < age

    def stop(self):
        self.stopped = True
        for w in self.work:
            if isinstance(w, Child): w.stop()
            elif w: w.cancel()
        self.work = []

    running = staticmethod(running)

    def check(self, cb):
        def got(rc, out, err):
            try:
                i = json.loads(out)
            except ValueError:
                i = {}
            i['running'] = lock_owner(); cb(i)
        Child([APTINFO], got)

    # ------------------------------------------------------------------------------------------ plan
    def names(self, cb):
        """PackageKit accepts only the names from its own list of updates: (package, architecture) -> its name"""
        self.known = {}
        def on(kind, *a):
            if kind == 'package':
                f = a[1].split(';'); self.known[f[0], f[2]] = a[1]
        self.begin('GetUpdates', GLib.Variant('(t)', (0,)), lambda code, err, text: cb(code, err, text), on)

    def pkids(self, us):
        return [self.known[i[0], i[1]] for u in us if u.kind == 'apt' for i in u.items if (i[0], i[1]) in self.known]

    def plan(self, us, cb):
        """what installing these really does: PackageKit's own simulation names the removals"""
        ids = []; p = {'remove': [], 'need': sum(int(u.size * 2.5) for u in us if u.kind != 'apt'), 'free': -1}
        if not any(u.kind == 'apt' for u in us):
            if any(u.kind == 'svcpack' for u in us):
                if not os.path.exists(svcpack.SIGNERS): p['error'] = ('', svcpack.UNPROVEN % us[0].title, '')       # before anybody types a password
                elif lock_owner(): p['error'] = ('', BUSY % lock_owner(), 'lock')
            try:
                s = os.statvfs('/'); p['free'] = s.f_bavail * s.f_frsize
            except OSError:
                pass
            GLib.idle_add(lambda: cb(p) and False)
            return
        who = lock_owner()
        if who:
            p['error'] = ('', BUSY % who, 'lock'); GLib.idle_add(lambda: cb(p) and False)
            return
        gone, new, info = [], [], {}
        def got(rc, out, err):
            try:
                i = json.loads(out)
            except ValueError:
                p['error'] = ('', 'The list of installed components could not be read.\n\n' + (err.strip().splitlines() or [''])[-1], ''); cb(p)
                return
            info.update(i); pl = i.get('plan') or {}
            if i.get('interrupted') or i.get('half') or i.get('broken'):
                p['error'] = ('', '', 'repair'); p['info'] = i; cb(p)
                return
            p['need'] += max(0, pl.get('download', 0)) + max(0, pl.get('space', 0)) + 100 * 1048576; p['free'] = i.get('free_root', -1); p['known'] = pl.get('remove', [])
            if any(n['name'].startswith('linux-image-') for n in pl.get('install', ())) and 0 <= i.get('free_boot', -1) < 200 * 1048576:
                p['need'], p['free'] = 200 * 1048576, i['free_boot']
            self.names(simulate)
        def simulate(code, err, text):
            ids[:] = self.pkids(us)
            if code != 1:
                return end(code, err, text)
            if len(ids) < sum(len(u.items) for u in us if u.kind == 'apt'):
                p['error'] = ('', 'The list of updates has changed since the last scan. Windows Update will scan your computer again.', 'rescan'); cb(p)
                return
            self.begin('UpdatePackages', GLib.Variant('(tas)', (SIMULATE | TRUSTED, ids)), end, on)
        def on(kind, *a):
            if kind == 'package' and a[0] in (13, 15): gone.append(a[1:])
            elif kind == 'package' and a[0] == 12: new.append(a[1])
        def end(code, err, text):
            if err in (E_LOCK, E_LOCKREQ):
                p['error'] = ('', BUSY % (lock_owner() or 'Automatic Updates'), 'lock')
            elif err == E_UNFINISHED or code == 11:
                p['error'] = ('', '', 'repair')
            elif err == E_AUTH:
                p['error'] = ('', '', 'cancelled')
            elif code != 1 and err != E_NOTHING:
                p['error'] = ('', 'Windows Update could not work out how to install the selected updates.\n\n' + why(err, text), '')
            known = {k['name']: k for k in p.get('known', ())}
            p['remove'] = [dict({'name': g[0].split(';')[0], 'ver': g[0].split(';')[1], 'summary': g[1]}, **known.get(g[0].split(';')[0], {})) for g in gone]; p['new'] = new; cb(p)
        Child([APTINFO] + ['%s:%s' % (i[0], i[1]) if i[1] != 'all' else i[0] for u in us if u.kind == 'apt' for i in u.items], got)

    # ------------------------------------------------------------------------------------------ install
    def install(self, us, plan, progress, done, accept_eula=None):
        """apt first and in one piece, then the others one after another"""
        r = {'ok': [], 'failed': [], 'cancelled': False, 'restart': False, 'conffiles': [], 'repair': None}; self.asked = False; start = time.time()
        apt = [u for u in us if u.kind == 'apt']; snaps = [u for u in us if u.kind == 'snap']; jobs = [j for j in (apt, snaps) if j] + [[u] for u in us if u.kind not in ('apt', 'snap')]
        weight = lambda j: sum(u.size for u in j) + 3e6; total = sum(weight(j) for j in jobs) or 1; before = [0.0]

        def nxt():
            if r.get('halt'):               # no network, or the password was refused: do not try (and ask) again for each of the others
                r['failed'] += [(u, r['halt']) for j in jobs for u in j]; jobs.clear()
            if not jobs or r['cancelled']:
                return over()
            j = jobs[0]; w = weight(j) / total
            def prog(p):
                if 'inst' in p: p['inst'] = before[0] + w * p['inst'] if p['inst'] is not None else (before[0] or None)
                progress(p)
            def end():
                jobs.pop(0); before[0] += w; nxt()
            {'apt': self.apt_job, 'svcpack': self.svcpack_job}.get(j[0].kind, self.other_job)(j, r, prog, end, accept_eula)

        def over():
            self.job = None; flag = '/run/reboot-required'
            try:
                r['restart'] = os.stat(flag).st_mtime > start - 1 and bool(r['ok'])
            except OSError:
                pass
            r['restart'] = r['restart'] or any(u.restart for u in r['ok'])
            if apt: r['conffiles'] = kept_settings(start)
            self.record(r, start); done(r)
        nxt()

    def cancel(self):
        self.asked = True
        if isinstance(self.job, Transaction): self.job.cancel()
        elif self.job and self.job.talk: self.job.answer('cancel')      # root's helper cannot get a signal from here
        elif self.job: self.job.term()

    def apt_job(self, us, r, prog, end, accept):
        ids = self.pkids(us); title = {i[0]: u.title for u in us for i in u.items}; st = {'t0': 0.0, 'got': 0, 'seen': 0, 'inst': 0.0, 'eula': None, 'item': ''}; size = sum(u.size for u in us); many = max(1, len(ids)) * 2

        def on(kind, *a):
            if kind == 'package':
                n = a[1].split(';')[0]
                for x in us:
                    if n in x.needs: title.setdefault(n, x.title)
                st['item'] = title.get(n) or 'shared components'
                if a[0] in (11, 12, 13, 14): st['seen'] += 1        # one report when a package is copied, one when it is set up
            elif kind == 'eula':
                st['eula'] = a
            if kind in ('package', 'props'):
                t = self.job.props if isinstance(self.job, Transaction) else {}
                s, pc = t.get('Status', 0), t.get('Percentage', 101); free = bool(t.get('AllowCancel', True)); p = {'cancel': free and not self.asked}
                if s == 8:
                    now = time.time(); st['t0'] = st['t0'] or now; rest = t.get('DownloadSizeRemaining', 0) or (int(size * (100 - pc) / 100) if pc <= 100 else size)
                    f = max(0.0, min(1.0, 1 - rest / size)) if size else None
                    if pc <= 100: f = max(f or 0, pc / 100.0) if pc < 100 else 1.0
                    gone = now - st['t0']
                    p.update(phase='download', item='Downloading %s...' % st['item'] if st['item'] else 'Downloading...', frac=f, size='%s of %s' % (size_text(size * (f or 0)) if f else '0 KB', size_text(size)), left=left(gone * (1 - f) / f) if f and f > 0.02 and gone > 2 else '')
                elif s in (30, 31):
                    p.update(phase='wait' if s == 30 else 'download', item='Waiting for the other program to finish...' if s == 30 else 'Waiting for the administrator password...')
                elif s in (9, 10, 6, 7, 14, 16, 26):
                    st['inst'] = max(st['inst'], pc / 100.0 if pc <= 100 else 0, min(.98, st['seen'] / many))
                    p.update(phase='install', frac=1.0, size=size_text(size), left='', inst=st['inst'], item='Installing %s...' % st['item'] if st['item'] else 'Installing...')
                elif not free:          # between download and installation dpkg already works
                    p.update(phase='install', frac=1.0, size=size_text(size), left='', item='Preparing to install...')
                else:
                    p.update(item='Preparing to download...')
                prog(p)

        def finished(code, err, text):
            if st['eula'] and code == 5:
                e = st['eula']; st['eula'] = None
                if accept and accept(title.get(e[1].split(';')[0], e[1].split(';')[0]), e[3]):
                    self.job = self.begin('AcceptEula', GLib.Variant('(s)', (e[0],)), lambda *a: go())
                else:
                    r['cancelled'] = True; end()
                return
            if code == 1:
                r['ok'] += us; prog({'inst': 1.0}); end()
                return
            # it stopped: see what is installed now and what is not
            def got(rc, out, e2):
                try:
                    i = json.loads(out)
                except ValueError:
                    i = {}
                rest = {(p['name'], p['arch']) for p in i.get('packages', ())}; half = set(i.get('half') or ())
                stopped = err == E_CANCEL or code == 3
                for u in us:
                    if i and not any((x[0], x[1]) in rest or x[0] in half for x in u.items): r['ok'].append(u)
                    elif not stopped: r['failed'].append((u, why(err, text)))
                r['cancelled'] = stopped
                if err in (E_NONET, E_AUTH) or not stopped and not Gio.NetworkMonitor.get_default().get_network_available(): r['halt'] = why(E_DOWNLOAD if err != E_AUTH else err, text)
                if (i.get('interrupted') or half or i.get('broken')) and not lock_owner(): r['repair'] = i
                end()
            Child([APTINFO], got)

        def go():
            self.job = self.begin('UpdatePackages', GLib.Variant('(tas)', (TRUSTED, ids)), finished, on)
        go()

    def other_job(self, us, r, prog, end, accept):
        u = us[0]; last = ['']; what = 'Installing %s...' % (u.title if len(us) == 1 else 'updates for %d programs' % len(us)); safe = u.kind in ('snap', 'flatpak')
        size = sum(x.size for x in us); st = {'t0': 0.0, 'all': u.kind != 'snap'}       # snapd reports the bytes; the others only a percentage
        prog({'phase': 'install', 'item': what, 'frac': None, 'size': size_text(sum(x.size for x in us)) if u.size else '', 'left': '', 'inst': 0.0, 'cancel': safe and not self.asked})

        def each(l):
            if l.startswith('D '):
                n = int(l[2:]); f = min(1.0, n / size) if size else 1.0; st['all'] = f > .995; now = time.time(); st['t0'] = st['t0'] or now; gone = now - st['t0']
                if not st['all']:
                    prog({'phase': 'download', 'item': 'Downloading' + what[10:], 'frac': f, 'size': '%s of %s' % (size_text(n) if n else '0 KB', size_text(size)), 'left': left(gone * (1 - f) / f) if f > .02 and gone > 2 else '', 'cancel': not self.asked})
            elif l.startswith('P '):
                n = int(l.split(' ', 2)[1]); f = n / 100.0 if n >= 0 else None
                if u.kind == 'snap' and not self.asked:
                    if st['all']: prog({'phase': 'install', 'item': what, 'frac': 1.0, 'size': size_text(size), 'left': '', 'inst': f or 0.0, 'cancel': True})
                    return
                prog({'phase': 'install', 'item': 'Canceling the installation...' if self.asked else what, 'frac': f, 'inst': f or 0.0, 'cancel': safe and not self.asked})
            else:
                last[0] = l

        def finished(rc, out, err):
            if last[0] == 'OK' and rc == 0:
                r['ok'] += us
            elif last[0] == 'FAIL canceled':
                r['cancelled'] = True
            elif rc in (126, 127) and not last[0] or last[0] == 'FAIL auth':
                r['halt'] = why(E_AUTH, ''); r['failed'] += [(x, r['halt']) for x in us]
            else:
                t = last[0][5:].strip() or 'The update could not be installed.'
                if len(us) == 1:
                    r['failed'].append((u, t))
                else:                       # one request for all snaps: see which of them are still old
                    def left_over(rc, out, err):
                        try:
                            j = json.loads(out); old = None if j.get('errors') else {n for x in j['updates'] for n in x['names']}
                        except (ValueError, KeyError):
                            old = None
                        for x in us:
                            if old is not None and not old & set(x.names): r['ok'].append(x)
                            else: r['failed'].append((x, t))
                        end()
                    self.job = Child([SOURCES, 'list', 'snap'], left_over)
                    return
            end()
        self.job = Child(PKEXEC + [HELPER, 'oe-update'] if u.kind == 'oe' else [SOURCES, 'install', u.kind] + [n for x in us for n in x.names], finished, each)

    def svcpack_job(self, us, r, prog, end, accept):
        """root's helper fetches and checks the file and opens its Setup; that wizard does the rest (App.follow)"""
        u = us[0]; last = ['']; size = u.size; st = {'t0': 0.0, 'n0': 0}
        prog({'phase': 'download', 'item': 'Waiting for the administrator password...', 'frac': 0.0, 'size': '0 KB of ' + size_text(size), 'left': '', 'inst': 0.0, 'cancel': False})

        def each(l):
            if l.startswith('D '):
                n = int(l[2:]); f = min(1.0, n / size); now = time.time()
                if not st['t0']: st['t0'], st['n0'] = now, n            # it may go on where an earlier download stopped
                gone, got = now - st['t0'], n - st['n0']
                prog({'phase': 'download', 'item': 'Downloading %s...' % u.title, 'frac': f, 'size': '%s of %s' % (size_text(n) if n else '0 KB', size_text(size)), 'left': left(gone * (size - n) / got) if got and gone > 2 else '', 'cancel': not self.asked})
            elif l.startswith('P '):
                n, t = l.split(' ', 2)[1:]; n = int(n)
                prog({'phase': 'install', 'item': t, 'frac': 1.0, 'size': size_text(size), 'left': '', 'inst': n / 100.0 if n >= 0 else None, 'cancel': False} if not t.startswith('Preparing') else {'item': t, 'cancel': not self.asked})
            else:
                last[0] = l

        def finished(rc, out, err):
            if last[0] == 'OK' and rc == 0: r['setup'] = u; self.save_rows(self.recorded() + [self.row(u, 'Started', time.time())])
            elif last[0] == 'FAIL canceled': r['cancelled'] = True
            elif rc in (126, 127) and not last[0]: r['closed'] = True       # the password question was closed: nothing happened, nothing to say
            else: r['failed'].append((u, last[0][5:].strip() or 'The service pack could not be installed. (0x80004005)'))
            end()
        self.job = Child(PKEXEC + [HELPER, 'service-pack', str(u.release)], finished, each, talk=True)

    @staticmethod
    def setup_open():
        """is the wizard of a service pack on this person's screen?"""
        for d in glob.glob('/proc/[0-9]*'):
            try:
                if os.stat(d).st_uid == os.getuid() and WIZARD.encode() in open(d + '/cmdline', 'rb').read().split(b'\0'): return True
            except OSError:
                pass
        return False

    # ------------------------------------------------------------------------------------------ repair
    def repair(self, progress, done, confirm):
        last = ['']
        def each(l):
            if l.startswith('P '):
                _, n, t = l.split(' ', 2); progress({'item': t, 'inst': int(n) / 100.0 if int(n) >= 0 else None})
            elif l.startswith('REMOVE '):       # it waits for the answer; nothing is removed without a yes
                c.answer('yes' if confirm(json.loads(l[7:])) else 'no')
            else:
                last[0] = l
        def end(rc, out, err):
            done(last[0] == 'OK', '' if last[0] == 'OK' else 'You chose not to remove the items. The installation is still not complete.' if last[0] == 'FAIL refused' else 'The administrator password was not given.' if rc in (126, 127) else last[0][5:])
        c = Child(PKEXEC + [HELPER, 'repair'], end, each, talk=True)

    def restart(self):
        for a in (['paneless-shutdown', '--reboot'], ['systemctl', 'reboot']):
            if GLib.find_program_in_path(a[0]):
                Gio.Subprocess.new(a, 0)
                return

    # ------------------------------------------------------------------------------------------ Read more
    def changes(self, u, cb):
        if u.kind != 'apt':
            log = getattr(u, 'log', ''); GLib.idle_add(lambda: cb([('', log)] if log else [], '' if log else {'snap': 'The maker of this program does not publish a list of changes here.', 'oe': 'Mozilla publishes the list of changes on its Web site, www.thunderbird.net.'}.get(u.kind, '')) and False)
            return
        reads = u.reads[:12]; logs = []; src = {'%s;%s' % (x[0], x[3]): x for x in reads}; wait = 'Getting information about this update...'
        note = '' if len(u.reads) <= 12 else 'And %d more components.' % (len(u.reads) - 12)
        def on(kind, *a):
            if kind == 'detail':
                x = src.get(';'.join(a[0].split(';')[:2])); t = tidy(a[8] or '', a[9] or '')
                if t: logs.append(('%s  %s' % (x[4] if x else a[0].split(';')[0], a[0].split(';')[1]), t)); cb(list(logs), wait)
        def ask(code=1, err=0, text=''):
            ids = [self.known[x[0], x[1]] for x in reads if (x[0], x[1]) in self.known]
            self.begin('GetUpdateDetail', GLib.Variant('(as)', (ids,)), lambda code, err, text: cb(logs, note if logs else 'The list of changes could not be downloaded.'), on)
        ask() if getattr(self, 'known', None) else self.names(ask)

    # ------------------------------------------------------------------------------------------ history
    def record(self, r, start):
        """what apt's own log does not know: titles, failures, and the other sources"""
        self.save_rows(self.recorded() + [self.row(u, 'Successful', start) for u in r['ok']] + [self.row(u, 'Failed', start, w) for u, w in r['failed']])

    @staticmethod
    def row(u, status, start, note=''):
        return {'when': time.time(), 'status': status, 'title': u.title, 'source': 'Windows Update', 'kind': u.kind, 'items': ['%s  %s' % (i[0], i[3]) for i in u.items], 'note': note, 'start': start}

    @staticmethod
    def save_rows(rows):
        try:
            os.makedirs(DATA, exist_ok=True)
            with open(DATA + '/history.json.new', 'w') as f:
                json.dump(rows[-3000:], f)
            os.replace(DATA + '/history.json.new', DATA + '/history.json')
        except OSError:
            pass

    @staticmethod
    def recorded():
        try:
            return [x for x in json.load(open(DATA + '/history.json')) if isinstance(x, dict) and 'when' in x]
        except (OSError, ValueError):
            return []

    def history(self, more=None):
        """rows for the page; apt's log is read at once, the other services answer later through more()"""
        own = self.recorded(); new = svcpack_history(own); rows = []
        if new:                             # kept, also when the service pack is removed again
            own += new; self.save_rows(own)
        own = [x for x in own if x['status'] != 'Started']
        for t in apt_history(own):
            rows.append(t)
        rows += [x for x in own if x['status'] == 'Failed' or x.get('kind') not in ('apt', 'snap', 'flatpak', 'firmware') or x.get('kind') != 'apt' and self.other_rows is not None and not any(abs(o['when'] - x['when']) < 1800 for o in self.other_rows)]
        rows += self.other_rows or []
        if self.other_rows is None and more:
            self.other_rows = []
            def got(rc, out, err):
                try:
                    self.other_rows = json.loads(out)
                except ValueError:
                    return
                more()
            Child([SOURCES, 'history'], got)
        return rows


def svcpack_history(own):
    """service packs that their Setup has put on this computer and that this list does not know yet. The computer restarts at the
    end of Setup, and a file that was opened by hand never came through this window: only Setup's own list knows both."""
    try:
        inst = [x for x in json.load(open(SPLIST)) if isinstance(x, dict) and x.get('name') and x.get('date')]
    except (OSError, ValueError, TypeError):
        return []
    out = []
    for x in inst:
        t = 'Windows 2000 %s' % x['name']; mine = [o for o in own if o['title'] == t]
        try:
            when = x.get('time') or time.mktime(time.strptime(x['date'] + ' 12', '%Y-%m-%d %H'))
        except (ValueError, OverflowError):
            continue
        if not any(o['status'] == 'Successful' and (not x.get('time') or abs(o['when'] - when) < 86400) for o in mine):
            asked = any(o['status'] == 'Started' and -86400 < when - o['when'] < 86400 for o in mine)
            out.append({'when': when, 'status': 'Successful', 'title': t, 'source': 'Windows Update' if asked else 'Other', 'kind': 'svcpack', 'items': [], 'note': ''})
    return out


def sources_by_name():
    """package -> source package, from dpkg's own list"""
    m = {}; n = ''
    try:
        for l in open('/var/lib/dpkg/status', encoding='utf-8', errors='replace'):
            if l.startswith('Package: '): n = l[9:].strip(); m[n] = n
            elif l.startswith('Source: '): m[n] = l[8:].split()[0]
    except OSError:
        pass
    return m


def apt_history(own):
    """every finished apt run that updated something, as one row per part of the system"""
    text = ''
    for f in sorted(glob.glob(APTLOG + '*'), key=lambda f: -int((re.search(r'\.(\d+)', f[len(APTLOG):]) or [0, 0])[1])):
        try:
            text += (gzip.open if f.endswith('.gz') else open)(f, 'rt', encoding='utf-8', errors='replace').read() + '\n\n'
        except OSError:
            pass
    rows, src = [], None
    for b in re.split(r'\n\s*\n', text):
        k = dict(l.split(': ', 1) for l in b.splitlines() if ': ' in l)
        if 'Upgrade' not in k or 'End-Date' not in k and 'Error' not in k:
            continue
        when = lambda t: time.mktime(time.strptime(' '.join(t.split()), '%Y-%m-%d %H:%M:%S'))
        try:
            t0 = when(k['Start-Date']); t1 = when(k.get('End-Date', k['Start-Date']))
        except (ValueError, KeyError, OverflowError):
            continue
        src = src or sources_by_name(); cmd = k.get('Commandline', '')
        by = 'Automatic Updates' if 'unattended-upgrade' in cmd else 'Windows Update' if 'packagekit' in cmd else 'Command Prompt'
        mine = {i.split('  ')[0]: x for x in own if x.get('kind') == 'apt' and x['status'] == 'Successful' and x.get('start', x['when']) - 60 <= t0 <= x['when'] + 60 for i in x['items']} if by == 'Windows Update' else {}
        parts = {}
        for n, old, new in re.findall(r'(\S+?):\S+ \(([^,()]*), ([^()]*)\)', k['Upgrade']):
            if n == 'windows-2000-update': continue        # only carries a service pack's Setup, also of one that was canceled: svcpack_history() knows
            f = group.family(src.get(n, n)); key = mine[n]['title'] if n in mine else 'Update for ' + (f[1] if f else 'Other Windows 2000 Components')
            parts.setdefault(key, []).append('%s  %s \u2192 %s' % (n, old, new.split(',')[0]))
        for title, items in parts.items():
            rows.append({'when': t1, 'status': 'Failed' if k.get('Error') else 'Successful', 'title': title, 'source': by, 'items': items, 'note': k.get('Error', '')})
    return rows


def kept_settings(start):
    """settings files where dpkg kept the user's version and put the new default beside it"""
    out = []
    for d, ds, fs in os.walk('/etc'):
        for f in fs:
            if f.endswith(('.dpkg-dist', '.dpkg-new', '.ucf-dist')):
                try:
                    if os.stat(os.path.join(d, f)).st_ctime >= start: out.append(os.path.join(d, f).rsplit('.', 1)[0])
                except OSError:
                    pass
    return sorted(out)


def left(s):
    s = int(s); return '%d hr %d min' % (s // 3600, s % 3600 // 60) if s >= 3600 else '%d min %d sec' % (s // 60, s % 60) if s >= 60 else '%d sec' % max(1, s)


def why(code, text):
    t = ' '.join((text or '').split())
    return {E_NONET: 'This computer is not connected to the Internet. (0x80072EE7)', E_DOWNLOAD: 'The update could not be downloaded. Check your Internet connection, and then try again. (0x80072EE7)', E_SOURCES: 'The update could not be downloaded. Check your Internet connection, and then try again. (0x80072EE7)',
            E_DEPS: 'Something this update needs is not available yet. Windows Update will offer it again. (0x80240017)', E_LOCK: 'Another program is installing or removing software. Try again when it has finished. (0x80240016)', E_LOCKREQ: 'Another program is installing or removing software. Try again when it has finished. (0x80240016)',
            E_SPACE: 'There is not enough free space on drive C:. (0x80070070)', E_AUTH: 'The administrator password was not given. (0x80070005)', E_CONFIG: 'The update was copied, but it could not be set up. (0x80070643)', E_INSTALL: 'The update could not be installed. (0x80070643)',
            E_UNFINISHED: 'An earlier installation was interrupted and must be repaired first. (0x80240020)'}.get(code) or 'The update could not be installed. ' + (t[:300] or '(0x80004005)')


def tidy(text, changelog):
    """changelog entry without the mail addresses; long ones are cut"""
    t = (changelog if len(changelog) > len(text) else text).replace('\r', ''); t = re.sub(r'(?m)^\s*--\s.*$', '', t); t = re.sub(r'(?m)^={3,}.*={3,}$', '', t); t = re.sub(r'\n{3,}', '\n\n', t).strip()
    return t if len(t) < 5000 else t[:5000].rsplit('\n', 1)[0] + '\n...'
