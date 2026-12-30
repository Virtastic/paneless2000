# PANELESS Windows Update - the program: the pages and what their links do.
# Ubuntu updates (apt, snaps, Flatpaks, firmware, Outlook Express) in the look of the version 4 site.
import os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gdk, Gio, GLib
from paneless_menu import popup_at
from page import *
from site_ import Header, Footer, Toc, Item
import ieframe, group, dialogs, backend
import paneless_release
from ieframe import spawn
from group import size_text

URL = 'http://v4.windowsupdate.microsoft.com/en/default.asp'
TITLE = 'Microsoft Windows Update - Microsoft Internet Explorer'
CATS = (('critical', 'Critical Updates and Service Packs', 'View a list of automatically selected critical fixes and security updates for you to install.'),
        ('windows', 'Windows 2000', 'Pick from a list of updates for Windows.'),
        ('driver', 'Driver Updates', 'Pick from a list of updates for your hardware devices (modems, network cards, printers, and so on).'))
P_SPLASH = (9, 16, 10, 19)      # page margins, measured on the reference pictures


def para(*runs, **k):
    return Text(*runs, **k)


class App(Gtk.Application):
    def __init__(self):
        super().__init__(application_id='org.paneless.WindowsUpdate', flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.win = None; self.be = backend.make(); self.state = 'new'       # new -> scanning -> done | error
        self.updates, self.aside, self.info, self.other_errors = [], {}, {}, []
        self.page = None; self.back, self.fwd = [], []; self.open_items = set(); self.sort = (1, True); self.installing = None
        self.setup = None               # a service pack whose own Setup is open

    # ------------------------------------------------------------------------------------------ window
    def do_command_line(self, cl):
        args = cl.get_arguments()[1:]; first = self.win is None
        if first:
            self.build()
        self.win.present()
        if '--history' in args:
            self.show('history')
        elif '--updates' in args:       # from the tray balloon: go straight to the list
            if not self.installing and not self.setup and self.state != 'scanning':
                self.scan(quick=True)
        elif first:
            self.show('checking'); GLib.timeout_add(int(os.environ.get('PANELESS_WU_CHECK', '900')), self.checked)
        return 0

    def checked(self):
        if self.page == 'checking':
            self.show('welcome')
        return False

    def build(self):
        w = self.win = ieframe.Window(self, self.command); w.set_title(TITLE)
        g = Gdk.Display.get_default().get_primary_monitor() or Gdk.Display.get_default().get_monitor(0); g = g.get_workarea()
        w.set_default_size(min(792, g.width - 8), min(573, g.height - 27))
        self._st = lambda t: w.status.set(t or self.idle_status(), self.idle_value())
        self.head, self.foot, self.toc = Header(self.go, self._st), Footer(self.go, self._st), Toc(self._st)
        self.body = Frame(status=self._st); self.top = Canvas(status=self._st); self.list = Frame(status=self._st)
        self.split = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); self.split.pack_start(self.top, False, False, 0)
        self.split.pack_start(self.list, True, True, 0)
        self.stack = Gtk.Stack(); self.stack.add_named(self.body, 'one'); self.stack.add_named(self.split, 'two')
        self.top_h = 0; self.stack.connect('size-allocate', lambda *a: GLib.idle_add(self.fit_top))
        mid = Gtk.Box(); mid.pack_start(self.toc, False, False, 0); mid.pack_start(self.stack, True, True, 0)
        w.client.pack_start(self.head, False, False, 0); w.client.pack_start(mid, True, True, 0); w.client.pack_start(self.foot, False, False, 0)
        self.list.set_margin_start(17); self.list.set_margin_end(16)
        self.split.connect('draw', lambda s, cr: fill(cr, 0, 0, s.get_allocation().width, s.get_allocation().height, WHITE) and False)
        w.connect('delete-event', self.closing); w.connect('key-press-event', self.key)
        w.entry.set_text(URL); w.show_all(); self.body.cv.grab_focus(); w.entry.select_region(0, 0)
        GLib.idle_add(lambda: (self.body.cv.grab_focus(), w.entry.select_region(0, 0)) and False)

    def key(self, w, ev):
        if ev.keyval == Gdk.KEY_BackSpace and not isinstance(w.get_focus(), Gtk.Entry):
            self.command('back', 'click', None)
            return True
        return False

    def closing(self, *a):
        if self.installing:
            dialogs.message(self.win, 'Microsoft Internet Explorer', 'Windows Update is installing updates on your computer.\nPlease wait until the installation is finished.', 'warning')
            return True
        self.be.stop()
        return False

    def idle_status(self):
        return 'Scanning for updates...' if self.state == 'scanning' else 'Done'

    def idle_value(self):
        return self.pct / 100.0 if self.state == 'scanning' else 1.0 if self.page == 'checking' else None

    # ------------------------------------------------------------------------------------------ commands
    def command(self, name, how, ev):
        w = self.win
        if name in ('back', 'fwd') and how == 'menu':
            self.popup([(self.name_of(p), lambda i=i, n=name: self.jump(n, i)) for i, p in enumerate(reversed(self.back if name == 'back' else self.fwd))], name, ev)
        elif name in ('back', 'fwd'):
            self.jump(name, 0)
        elif name == 'home':
            self.go('welcome')
        elif name == 'refresh':
            if self.installing or self.setup:
                return
            if self.state == 'done' and self.page not in ('welcome', 'history', 'about', 'support', 'personalize'):
                self.scan()
            else:
                self.show(self.page or 'welcome', push=False)
        elif name == 'stop':
            self.stop_scan()
        elif name == 'close':
            w.close()
        elif name == 'go':
            t = (ev is None and w.entry.get_text() or '').strip()
            if t and 'windowsupdate' not in t.lower():
                spawn('xdg-open', t if '://' in t else 'http://' + t); w.entry.set_text(URL)
            else:
                self.go('welcome')
        elif name == 'addrlist':
            m = Gtk.Menu(); mi = Gtk.MenuItem(label=URL); mi.connect('activate', lambda i: self.go('welcome')); m.append(mi); m.show_all()
            m.set_size_request(w.dropw.get_allocation().width, -1); popup_at(m, w.dropw, Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST, ev)
        elif name == 'links':
            self.popup([('Windows Update', lambda: self.go('welcome')), ('Installation History', lambda: self.go('history'))], None, ev)
        elif name in ('search', 'favorites', 'new', 'open'):
            spawn('paneless-search') if name == 'search' else spawn('xdg-open', 'http://www.msn.com/') if name != 'open' else spawn('paneless-run')
        elif name == 'history':
            self.go('history')
        elif name in ('mail', 'readmail'):
            spawn('paneless-outlook-express')
        elif name == 'print':
            dialogs.print_page(w, self.body.cv if self.stack.get_visible_child_name() == 'one' else self.list.cv)
        elif name == 'save':
            pass
        elif name == 'props':
            dialogs.message(w, 'Properties', 'Windows Update\n\nProtocol:\tHyperText Transfer Protocol\nType:\tDrawn on this computer\nConnection:\tUpdates come from the update servers set up on this computer and are checked against their signatures.\nAddress:\t%s' % URL, 'info')
        elif name in ('v-tb', 'v-addr', 'v-status'):
            {'v-tb': w.tb, 'v-addr': w.addr, 'v-status': w.status}[name].set_visible(ev.get_active())
            {'v-tb': w.sep2, 'v-addr': w.sep3}.get(name, w.sep3).set_visible(ev.get_active() if name == 'v-tb' else True)
        elif name == 'full':
            (w.unfullscreen if w.get_window().get_state() & Gdk.WindowState.FULLSCREEN else w.fullscreen)()
        elif name == 'auto':
            spawn('paneless-cpl2', 'wuaucpl')
        elif name == 'inetopt':
            spawn('paneless-inetcpl') or spawn('paneless-control-panel')
        elif name == 'help':
            spawn('paneless-help', 'update')
        elif name == 'support':
            self.go('support')
        elif name == 'about':
            spawn('winver')

    def popup(self, items, over, ev):
        m = Gtk.Menu()
        for t, cb in items:
            mi = Gtk.MenuItem(label=t); mi.connect('activate', lambda i, cb=cb: cb()); m.append(mi)
        m.show_all()
        if over:
            m.popup_at_rect(self.win.tb.get_window(), self.win.tb.rect(over), Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST, ev)
        else:
            m.popup_at_pointer(ev)

    def go(self, where):
        """links of the header, footer and left pane"""
        if where in ('welcome', 'pick', 'review', 'history', 'personalize', 'support', 'about', 'critical', 'windows', 'driver', 'office'):
            self.show(where)
        elif where == 'arp':
            spawn('paneless-cpl2', 'appwiz')
        elif where == 'search':
            spawn('paneless-search')
        elif where == 'help':
            spawn('paneless-help')
        elif where == 'winver':
            spawn('winver')
        elif where == 'intl':
            spawn('paneless-cpl2', 'intl')
        elif where == 'access':
            spawn('paneless-cpl2', 'access')

    def name_of(self, p):
        return {'welcome': 'Windows Update', 'pick': 'Pick updates to install', 'review': 'Total Selected Updates', 'history': 'Installation History', 'personalize': 'Personalize Windows Update',
                'support': 'Get help and support', 'about': 'About Windows Update', 'office': 'Office Update', 'complete': 'Installation Complete'}.get(p) or dict((c[0], c[1]) for c in CATS).get(p, 'Windows Update')

    def jump(self, name, i):
        a, b = (self.back, self.fwd) if name == 'back' else (self.fwd, self.back)
        for _ in range(i + 1):
            if not a:
                break
            b.append(self.page); self.page = a.pop()
        self.show(self.page, push=False)

    # ------------------------------------------------------------------------------------------ pages
    def show(self, page, push=True):
        if (self.installing or self.setup) and page not in ('busy',):
            page = 'busy'
        if page in ('pick', 'review', 'critical', 'windows', 'driver', 'office') and self.state != 'done':
            page = 'scanning' if self.state == 'scanning' else 'error' if self.state == 'error' else 'welcome'
        transient = ('checking', 'scanning', 'busy', 'error', 'repair', None)
        if push and self.page not in transient and self.page != page:
            self.back.append(self.page); self.fwd = []
        self.page = page
        self.fill_toc(); self.win.enable('back', bool(self.back)); self.win.enable('fwd', bool(self.fwd))
        getattr(self, 'p_' + ('cat' if page in ('critical', 'windows', 'driver', 'office') else page))()
        self._st('')

    def one(self, *blocks, pad=P_SPLASH):
        self.stack.set_visible_child_name('one'); self.body.cv.set(V(*blocks, pad=pad)); self.body.cv.grab_focus()

    def fill_toc(self):
        on = self.state == 'done' and not self.installing and not self.setup; pg = self.page; n = lambda c: [u for u in self.updates if u.category == c]
        sel = [u for u in self.updates if u.selected]
        rows = [Item('Welcome', lambda: self.go('welcome'), 'Go to the Windows Update welcome page.', True, pg in ('welcome', 'checking', 'scanning', 'error'))]
        rows.append(Item('Pick updates to install', lambda: self.go('pick'), 'See which updates are available for your computer. Windows Update may need to scan your computer first.', on, pg == 'pick', expanded=on or None))
        if on:
            for c, t, tip in CATS:
                rows.append(Item('%s (%d)' % (t, len(n(c))), lambda c=c: self.go(c), tip, True, pg == c, sub=True))
        rows.append(Item('Review and install updates' + (' (%d)' % len(sel) if on else ''), lambda: self.go('review'), "View the updates you've selected, and start the installation process.", on, pg == 'review'))
        rows += ['Other Options', Item('View installation history', lambda: self.go('history'), "Keep track of what you've installed from Windows Update.", not self.installing and pg != 'checking', pg == 'history'),
                 Item('Personalize Windows Update', lambda: self.go('personalize'), 'Customize what you see when you use Windows Update.', not self.installing and pg not in ('checking', 'scanning'), pg == 'personalize'),
                 Item('Get help and support', lambda: self.go('support'), "Learn how to get help for issues with Windows Update or the items you've installed from it.", not self.installing, pg == 'support'),
                 'See Also', Item('About Windows Update', lambda: self.go('about'), 'Read information about Windows Update services.', not self.installing, pg == 'about')]
        self.toc.show(rows)

    def arrow_link(self, text, cb, tip=''):
        a = A(text, cb, tip)
        return H((Img('arrow', cb=cb, tip=tip), 30), (Text(a), None, 'm'))

    def p_welcome(self):
        tip = 'Start the Windows Update scan of your computer to determine which updates you need.'
        self.one(Heading('Welcome to Windows Update'), Gap(14), para("Get the latest updates available for your computer's operating system, software, and hardware."), Gap(13),
                 para('Windows Update scans your computer and provides you with a selection of updates tailored just for you.'), Gap(26), self.arrow_link('Scan for updates', self.scan, tip), Gap(26),
                 para(B('Note'), ' Windows Update does not collect any form of personally identifiable information from your computer.'),
                 para(A('Read our privacy statement', lambda: self.go('about'), 'Read about privacy and Windows Update.')))

    def p_checking(self):
        self.one(Heading('Checking for the latest version of the Windows Update software...'), Gap(14),
                 para('Depending on your connection speed, this might take a minute. During this time, Windows may ask for the password of an administrator. Check that the request comes from Windows Update, and then click ', B('OK'), ' to continue.'))

    def p_scanning(self):
        self.one(Heading('Windows Update is looking for available updates... %d%% complete' % self.pct))

    def p_busy(self):
        self.one(Heading('Please wait while the current installation completes.'))

    def p_pick(self):
        sp = [u for u in self.updates if u.exclusive]; crit = [u for u in self.updates if u.category == 'critical' and not u.exclusive]; rest = [u for u in self.updates if u.category != 'critical']
        extra = self.notes()
        if not self.updates:
            self.one(Heading('There are no updates available at this time'), Gap(14), para('There are no updates available for your computer. Please check back later.'), *extra)
            return
        other = 'To browse through these updates and select the ones you want to install, click a category title in the list.'
        b = [Heading('Pick updates to install'), Gap(14)]
        if crit:
            b += [para('Windows Update has found %d critical update%s for your computer.' % (len(crit), '' if len(crit) == 1 else 's')), Gap(13),
                  self.arrow_link('Review and install updates' if rest else 'Review and install critical updates', lambda: self.go('review'), "View the updates you've selected, and start the installation process."), Gap(13)]
        for u in sp:
            b += [para('Windows Update has %sfound ' % ('also ' if crit else ''), B(u.title), ' for your computer. It must be installed separately from all other updates.'), Gap(13),
                  self.arrow_link('View ' + u.title, lambda: self.go('critical'), 'Read about the service pack, and select it for installation.'), Gap(13)]
        if crit or sp:
            if rest:
                b.append(para('Windows Update has also found other updates for your computer. ' + other))
        else:
            b += [para('There are no critical updates available at this time.'), Gap(13), para('However, Windows Update has found other updates for your computer. ' + other)]
        self.one(*b, *extra)

    def notes(self):
        """what the scan could not offer, in small print under the pick page"""
        out = []
        ph, held, kept = (self.aside.get(k, ()) for k in ('phased', 'held', 'kept'))
        names = lambda l: ', '.join(p['name'] for p in l)
        if ph:
            out += [Gap(13), para(B('Note'), ' %d more update%s being released gradually and will be offered to this computer in the next few days. ' % (len(ph), ' is' if len(ph) == 1 else 's are'),
                                  A('Which ones?', lambda: dialogs.listing(self.win, 'Updates being released gradually', 'New updates are given to a few computers first, to find problems early. These will be offered to this computer later:', ph)))]
        if held:
            out += [Gap(13), para(B('Note'), ' You have chosen to keep the installed version of: %s.' % names(held))]
        if kept:
            out += [Gap(13), para(B('Note'), ' %d update%s cannot be installed yet, because something %s need%s is not available. Windows Update will offer %s when it is. ' % (
                len(kept), '' if len(kept) == 1 else 's', 'it' if len(kept) == 1 else 'they', 's' if len(kept) == 1 else '', 'it' if len(kept) == 1 else 'them'),
                A('Which ones?', lambda: dialogs.listing(self.win, 'Updates that must wait', 'These updates need something that is not available yet:', kept)))]
        for e in self.other_errors:
            out += [Gap(13), para(B('Note'), ' ' + e)]
        return out

    # ---- lists
    def set_top(self, block):
        self.top.set(block); self.top_h = 0; self.fit_top()

    def fit_top(self):
        """the fixed upper part is as high as its text needs at this width"""
        w = self.stack.get_allocation().width
        if self.top.root is not None and w > 100:
            h = self.top.root.layout(self.top, w)
            if h != self.top_h:
                self.top_h = h; self.top.set_size_request(-1, h)
        return False

    def two(self, head, sub, text, bar, items):
        self.stack.set_visible_child_name('two')
        top = V(V(Heading(head), Gap(10), para(sub, bold=True), Gap(6), para(*text) if isinstance(text, tuple) else para(text), minh=100, pad=(0, 0, 0, 1)), V(bar, border=(0, 0, 1, 0), bc=RULE), pad=(10, 16, 0, 17))
        self.set_top(top)
        self.list.cv.set(V(*items, pad=(1, 0, 10, 0))); self.list.cv.grab_focus()

    def total(self):
        s = [u for u in self.updates if u.selected]
        return 'Total: %d = %s' % (len(s), size_text(sum(u.size for u in s)) if s else '0 KB')

    def p_review(self):
        s = [u for u in self.updates if u.selected]
        bar = H((Button('Install Now', self.install, enabled=bool(s)), None, 'm'), (Text(self.total(), align='right'), 200, 'm'), pad=(0, 34, 0, 10), minh=50)
        items = [self.item(u, basket=True) for u in s] or [V(para('You have not selected any updates.'), pad=(8, 8, 8, 9))]
        self.two('Total Selected Updates', 'Review and install your selected updates',
                 "Review the list of items you have chosen to download and install on your computer. You can remove any item you don't want.", bar, items)

    def p_cat(self):
        c = self.page
        if c == 'office':
            us = [u for u in self.updates if ':office:' in u.id]; t = 'Office Update'; none = 'There are no updates for Microsoft Office at this time.'
        else:
            us = [u for u in self.updates if u.category == c]; t = dict((x[0], x[1]) for x in CATS)[c]
            none = {'critical': 'There are no critical updates available at this time.', 'windows': 'There are no updates for Windows 2000 available at this time.', 'driver': 'There are no driver updates available at this time.'}[c]
        text = {'critical': 'These updates fix known security issues. Windows Update has selected all of them for you. You can remove any item you do not want.' if not any(u.exclusive for u in us) else
                            'Updates that fix known security issues are selected for you. A service pack must be installed separately from all other updates, so it is not selected: to install it, click Add.',
                'driver': 'Pick from a list of updates for your hardware devices. To select an item, click Add.'}.get(c, 'To select an item, click Add. When you have finished, click Review and install updates.')
        bar = H((self.arrow_link('Review and install updates', lambda: self.go('review'), "View the updates you've selected, and start the installation process."), None, 'm'),
                (Text(self.total(), align='right'), 200, 'm'), pad=(0, 34, 0, 0), minh=50)
        self.two(t, 'Pick the updates to install' if us else 'No updates', text if us else none, bar, [self.item(u) for u in us])

    def item(self, u, basket=False):
        col = '#000000' if not u.note or u.selected else '#000000'
        more = A('Read more...', lambda: self.details(u), 'Read about this update, and see what it contains.')
        b = [para(B(u.title), colour=col), Gap(4), para('Download size: ', B(size_text(u.size) if u.size else 'unknown'), colour=col), para(u.desc + ' ', more, colour=col)]
        if u.exclusive:
            b.append(para(B('This item must be installed separately from all other updates.')))
        if u.needs:
            b.append(para(A('Show installation prerequisites', lambda: self.details(u), 'See the items that are installed automatically with this update.')))
        if u.drops:
            b.append(para(B('Installing this update removes: ' + ', '.join(u.drops) + '.')))
        if u.note:
            b.append(para(u.note, colour='#808080'))
        def pick(on):
            if on and not self.alone(u):
                return
            u.selected = on; keep = self.list.cv.adj.get_value(); self.show(self.page, push=False); GLib.idle_add(lambda: self.list.cv.adj.set_value(keep) and False)
        if basket:
            btn = H((Gap(0), None), (Button('Remove', lambda: pick(False), align='right'), 80), pad=(2, 6, 0, 0))
        else:
            btn = H((para(B('Selected for installation') if u.selected else '', align='right'), None, 'm'), (Button('Add', lambda: pick(True), enabled=not u.selected, minw=77), 77),
                    (Button('Remove', lambda: pick(False), enabled=u.selected), 77), gap=12, pad=(2, 6, 0, 0))
        return V(V(*b, btn, pad=(0, 0, 5, 1), border=(0, 0, 1, 0), bc=SILVER), pad=(4, 8, 0, 9))

    def alone(self, u):
        """before u is added: a service pack and other updates cannot be selected together. The questions are the site's own."""
        rest = [x for x in self.updates if x.selected and x is not u]; ex = next((x for x in rest if x.exclusive), None)
        if u.exclusive and rest:
            t = ('%s must be installed separately from all other updates.\n\nIf you add %s to your list of total selected updates, Windows Update automatically removes any other items from your list.\n\n'
                 'To remove all other items and add %s, click OK.\nTo return to browsing without adding %s, click Cancel.') % ((u.title,) * 4)
        elif ex:
            t = ('Your list of total selected updates currently contains %s, which is an exclusive item and must be installed separately from all other updates.\n\n'
                 'To remove %s from your list, and add %s instead, click OK.\nTo keep %s, without adding %s, click Cancel.') % (ex.title, ex.title, u.title, ex.title, u.title)
        else:
            return True
        if not dialogs.confirm(self.win, t):
            return False
        for x in rest if u.exclusive else [ex]:
            x.selected = False
        return True

    def details(self, u):
        dialogs.Details(self.win, u, self.be)

    # ---- the other pages
    def p_history(self):
        rows = self.be.history(lambda: self.page == 'history' and self.p_history()); col, down = self.sort
        rows.sort(key=lambda r: (r[('status', 'when', 'title', 'source')[col]], r['when']), reverse=down)
        intro = ("Keep track of what you've installed from Windows Update." + (' To sort by status, date, description, or source, click the column headers.' if rows else ''),)
        b = [Heading('Installation History'), Gap(14), para(*intro), Gap(13)]
        if rows:
            b += [para(B('Note'), " The items listed on this page reflect only the actions recorded on this computer. If you have subsequently restored your computer, or reinstalled or uninstalled programs, "
                       'some items listed here might no longer be installed on your computer.'), Gap(13), HistoryHead(self.sort, self.resort)]
        else:
            b.append(para('You have not installed any updates.'))
        self.one(*b, *[HistoryRow(r, i % 2, lambda r=r: dialogs.history_item(self.win, r)) for i, r in enumerate(rows)])

    def resort(self, c):
        self.sort = (c, not self.sort[1] if self.sort[0] == c else c == 1); self.show('history', push=False)

    def p_personalize(self):
        bar = lambda t: V(para(t, bold=True, colour='#ffffff'), pad=(5, 5, 5, 5), bg=TABLEHEAD)
        p = self.be.prefs; tick = lambda k, t, d: H((CheckBox(p[k], lambda: (p.__setitem__(k, not p[k]), self.show('personalize', push=False))), 20), (V(para(A(t, lambda: (p.__setitem__(k, not p[k]), self.show('personalize', push=False)), d))), None))
        self.one(H((Heading('Personalize your Windows Update experience'), None), (Button('Save Settings', self.save_prefs, align='right'), 110)), Gap(14),
                 para('Pick from the following items to specify what you see when you use Windows Update. To apply your changes, click Save Settings.'), Gap(8),
                 bar('Set options for Windows Update'), Gap(8), para('Windows can install updates automatically. '), para(A('Automatic Updates settings', lambda: self.command('auto', 'click', None), 'Open Automatic Updates in Control Panel.')), Gap(12),
                 bar('Choose which categories and updates to display on Windows Update'), Gap(8),
                 tick('snap', 'Internet Explorer and programs from Software Installation', 'Show updates for these programs.'), Gap(6), tick('flatpak', 'Games and other added programs', 'Show updates for games and other added programs.'), Gap(6),
                 tick('firmware', "Firmware for this computer's hardware (never selected automatically)", 'Show firmware updates.'))

    def save_prefs(self):
        self.be.save_prefs(); self.scan()

    def p_support(self):
        self.one(Heading('Getting Help and Support'), Gap(14), para('If you have questions about or problems with Windows Update or the product updates offered here, help is available.'), Gap(13),
                 H((Gap(0), 16), (V(para(A('Read about keeping your computer up to date in Windows 2000 Help.', lambda: spawn('paneless-help', 'update'))), Gap(6),
                                    para(A('Check the installation of Windows, and repair it if an update was interrupted.', self.check_repair)), Gap(6),
                                    para(A('View your installation history.', lambda: self.go('history'))), Gap(6),
                                    para(A('Ask other users online.', lambda: spawn('xdg-open', 'https://askubuntu.com/'), 'https://askubuntu.com/'))), None)), Gap(16),
                 para('Where updates come from', bold=True), Gap(5),
                 para('Windows Update installs updates from the update servers for this system and from the other sources set up on this computer. Every package is checked against the signature of its source before it is installed.'))

    def p_about(self):
        h = lambda t: para(t, bold=True, font=('Tahoma', 12))
        self.one(Heading('About Windows Update'), Gap(14), para('Windows Update keeps this computer up to date. It scans the computer, shows the updates that are available for it, and installs the ones you choose.'), Gap(13),
                 h('What it covers'), Gap(4), para('Windows 2000 and all programs and drivers that came with it, Internet Explorer, Outlook Express, programs from Software Installation, games, and firmware for the hardware of this computer.'), Gap(13),
                 h('Critical updates'), Gap(4), para('Updates that fix security issues are listed under Critical Updates and Service Packs and are selected for you. All other updates are installed only if you add them.'), Gap(13),
                 h('Privacy'), Gap(4), para('Windows Update does not collect any form of personally identifiable information. To find updates, this computer downloads the public package lists of its update sources and compares them here. '
                                            'The servers see only its Internet address and which files it downloads.'), Gap(13),
                 h('Terms of use'), Gap(4), para('Each package has its own licence, stored on this computer. If an update has a licence agreement that must be accepted, Windows Update shows it before the installation.'))

    def p_error(self):
        t, text, code = self.error
        self.one(H((Img(icon='dialog-information' if code == '0x80240016' else 'dialog-error', size=32), 42), (V(Heading(t), Gap(12), para(text), Gap(13), *([para('Error number: ' + code, colour='#808080'), Gap(13)] if code else []),
                                                               self.arrow_link('Try again', self.scan, 'Scan for updates again.')), None)))

    def p_complete(self):
        r = self.result; b = []
        names = lambda l: V(*[para('\u2022  ' + x, colour='#000000') for x in l], pad=(0, 0, 0, 12))
        ok, bad = r['ok'], r['failed']
        if ok and not bad and not r['cancelled']:
            head, icon = 'Installation Complete', 'complete'
        elif ok:
            head, icon = 'Installation Partly Complete', 'warning'
        else:
            head, icon = ('Installation Canceled', 'warning') if r['cancelled'] else ('Installation Failed', 'failed')
        if ok:
            b += [para('The following updates have been successfully installed:'), Gap(6), names(u.title for u in ok), Gap(13)]
        if r['cancelled']:
            b += [para('You canceled the installation. No updates were installed.' if not ok else 'You canceled the rest of the installation.'), Gap(13)]
        if bad:         # one reason, then everything it concerns
            for i, why in enumerate(dict.fromkeys(w for _, w in bad)):
                b += [para('The following updates were not installed:' if not i else 'And these:'), Gap(6), names(u.title for u, w in bad if w == why), Gap(6), para(B('Reason: '), why), Gap(13)]
        if r.get('conffiles'):
            b += [para(B('Note'), ' You or Windows had changed %d settings file%s, so your version was kept. The new default is stored next to it with the ending .dpkg-dist: ' % (len(r['conffiles']), '' if len(r['conffiles']) == 1 else 's') + ', '.join(r['conffiles']) + '.'), Gap(13)]
        if r.get('restart'):
            b += [para('You must restart your computer to complete the installation.'), Gap(6), self.arrow_link('Restart now', self.restart, 'Close all programs and restart the computer.'), Gap(13)]
        b.append(para(A('View installation history', lambda: self.go('history'), "Keep track of what you've installed from Windows Update.")))
        if bad or r['cancelled']:
            b += [Gap(6), para(A('Scan for updates', self.scan, 'Scan your computer again.'))]
        self.one(H((Img(icon='dialog-warning', size=32) if icon == 'warning' else Img(icon), 42), (V(Heading(head), Gap(12), *b), None)))

    # ------------------------------------------------------------------------------------------ scan
    def scan(self, quick=False):
        if self.installing or self.setup or self.state == 'scanning':
            return
        self.state, self.pct = 'scanning', 0; self.win.busy(True); self.show('scanning')
        self.be.scan(self.scan_progress, self.scan_done, quick)

    def scan_progress(self, pct):
        pct = int(max(self.pct, min(100, pct)))
        if pct != self.pct:
            self.pct = pct
            if self.page == 'scanning':
                self.p_scanning()
            self._st('')

    def stop_scan(self):
        if self.state == 'scanning':
            self.be.stop(); self.state = 'new'; self.win.busy(False); self.show('welcome', push=False)

    def scan_done(self, r):
        self.win.busy(False)
        if r.get('error'):
            self.state, self.error = 'error', r['error']; self.show('error')
            return
        only = os.environ.get('PANELESS_WU_ONLY')         # tests: preselect these entries only
        for u in r['updates'] if only else ():
            u.selected = bool(re.search(only, u.id))
        self.state = 'done'; self.updates, self.aside, self.info, self.other_errors = r['updates'], r['aside'], r['info'], r.get('notes', [])
        self.show('pick')
        if r['info'].get('interrupted') or r['info'].get('half') or r['info'].get('broken'):
            GLib.idle_add(self.offer_repair)

    # ------------------------------------------------------------------------------------------ repair
    def offer_repair(self):
        i = self.info; half = i.get('half') or []
        t = 'The last installation of updates was interrupted, and some components are not completely installed.' if i.get('interrupted') or half else 'Some components of Windows are missing parts they need.'
        if half:
            t += '\n\nNot finished: ' + ', '.join(half[:12]) + (' and %d more' % (len(half) - 12) if len(half) > 12 else '') + '.'
        if dialogs.message(self.win, 'Windows Update', t + '\n\nWindows can finish the installation now. Until then, no other updates can be installed.\n\nDo you want to repair the installation?', 'warning', ('Yes', 'No')) == 'Yes':
            self.repair()

    def check_repair(self):
        def done(info):
            if info.get('running'):
                dialogs.message(self.win, 'Windows Update', self.be.running(info['running'])[1], 'info')
            elif info.get('interrupted') or info.get('half') or info.get('broken'):
                self.info = info; self.offer_repair()
            else:
                dialogs.message(self.win, 'Windows Update', 'Windows checked the installed components. No unfinished or damaged installation was found.', 'info')
        self.be.check(done)

    def repair(self):
        d = dialogs.Progress(self.win, 'repair'); self.installing = d

        def done(ok, text):
            d.finish(); self.installing = None
            dialogs.message(self.win, 'Windows Update', 'The installation was repaired.' if ok else 'The installation could not be repaired.\n\n' + text, 'info' if ok else 'error')
            self.scan()
        self.be.repair(d.update, done, self.confirm_removal)

    def confirm_removal(self, names):
        return dialogs.removal(self.win, names) if names else True

    # ------------------------------------------------------------------------------------------ install
    def install(self):
        s = [u for u in self.updates if u.selected]
        if not s or self.installing or self.setup:
            return
        ex = next((u for u in s if u.exclusive), None)
        if ex:
            s = [ex]
            if any(u.category == 'critical' and u is not ex for u in self.updates) and not dialogs.confirm(self.win, (
                    'Your list of total selected updates currently contains %s, which is an exclusive item and must be installed separately from all other updates.\n\n'
                    'To continue installing %s, click OK. To install the remaining updates when installation is complete, click Review and install updates, and then click Install Now. '
                    'To return to your total selected updates without installing %s, click Cancel.') % ((ex.title,) * 3)):
                return
        self.win.status.set('Checking the selected updates...'); self.win.busy(True)
        self.be.plan(s, lambda p: self.planned(s, p))

    def planned(self, s, plan):
        self.win.busy(False); self._st('')
        if plan.get('error'):
            t, text, code = plan['error']
            if code == 'lock':
                if dialogs.message(self.win, 'Windows Update', text, 'warning', ('Retry', 'Cancel')) == 'Retry':
                    self.install()
            elif code == 'repair':
                self.info = plan.get('info') or dict(self.info, interrupted=True); self.offer_repair()
            elif code != 'cancelled':
                dialogs.message(self.win, 'Windows Update', text, 'info' if code == 'rescan' else 'error')
                if code == 'rescan':
                    self.scan(quick=True)
            return
        if plan.get('remove') and not dialogs.removal(self.win, plan['remove']):
            return
        need, free = plan.get('need', 0), plan.get('free', -1)
        if free >= 0 and need > free:
            if dialogs.message(self.win, 'Windows Update', 'There is not enough free space on drive C: to install the selected updates.\n\nSpace needed: %s\nSpace available: %s\n\nYou can free disk space with Disk Cleanup, or select fewer updates.' % (size_text(need), size_text(free)),
                               'error', ('Disk Cleanup', 'Cancel')) == 'Disk Cleanup':
                spawn('paneless-cleanmgr')
            return
        lic = [(u, u.eula) for u in s if u.eula]
        if lic and not dialogs.eula(self.win, lic):
            return
        d = dialogs.Progress(self.win, 'install', self.be.cancel); self.installing = d; self.show('busy')
        self.be.install(s, plan, d.update, lambda r: self.installed(s, d, r), self.accept_eula)

    def accept_eula(self, title, text):
        return dialogs.eula(self.win, [(type('U', (), {'title': title}), text)])

    def installed(self, s, d, r):
        d.finish(); self.installing = None
        if r.get('closed'):
            return self.show('review', push=False)
        if r.get('setup'):
            return self.follow(s, d, r)
        self.result = r
        done = {id(u) for u in r['ok']}; self.updates = [u for u in self.updates if id(u) not in done]
        self.back = []; self.page = None; self.show('complete')
        if r.get('repair'):         # never restart into a half-installed system without offering this
            self.info = r['repair']; self.offer_repair()
        elif r.get('restart') and not r.get('told') and dialogs.restart(self.win):
            self.restart()

    def follow(self, s, d, r):
        """the service pack's Setup is open: wait for it, then say what became of it. This window may be closed meanwhile."""
        u = self.setup = r.pop('setup'); self.show('busy'); seen = [0]

        def look():
            if self.be.setup_open():
                seen[0] = 99
                return True
            seen[0] += 1
            if seen[0] < 10:                # it needs a moment to open
                return True
            self.setup = None
            if paneless_release.release() >= u.release:
                r['ok'] = [u]; r['restart'] = r['told'] = True; self.be.record(r, 0)       # Setup has asked about the restart already
            elif seen[0] < 99:
                r['failed'] = [(u, 'Setup did not start. Your system has not been modified. (0x80070643)')]; self.be.record(r, 0)
            else:
                r['cancelled'] = True
            d.finish = lambda: None; self.installed(s, d, r)
            return False
        GLib.timeout_add(1000, look)

    def restart(self):
        self.be.restart()


class CheckBox(Block):
    """13 px Win2K check box"""
    def __init__(self, on, cb):
        self.on, self.cb, self.enabled, self.tip = on, cb, True, ''

    def layout(self, cv, w):
        self.w, self.h = w, 13
        return 13

    def draw(self, cv, cr, x, y):
        g, d = rgb('808080'), rgb('404040')
        fill(cr, x, y, 13, 13, WHITE); fill(cr, x, y, 12, 1, g); fill(cr, x, y, 1, 12, g); fill(cr, x + 1, y + 1, 10, 1, d); fill(cr, x + 1, y + 1, 1, 10, d); fill(cr, x + 11, y + 1, 1, 11, FACE); fill(cr, x + 1, y + 11, 11, 1, FACE)
        if self.on:
            for i, j in enumerate((5, 6, 7, 6, 5, 4, 3)):
                fill(cr, x + 3 + i, y + j, 1, 3, BLACK)

    def targets(self, x, y):
        yield (x, y, 13, 13), self, self


COLS = (('Status', .15), ('Date', .30), ('Description', .40), ('Source', .15))
WORD = (50, 61, 71, 62)         # longest word of each column in Tahoma 8pt: Successful, Wednesday, Cryptographic, Add/Remove


def columns(w):
    """the site's percentages, but as in Internet Explorer no column is narrower than its longest word"""
    c = [max(int(w * f), n + 17) for (_, f), n in zip(COLS, WORD)]
    for i in (1, 2):            # what the narrow columns gained comes from the wide ones
        c[i] -= min(max(0, sum(c) - w), c[i] - WORD[i] - 17)
    return c


class HistoryHead(Block):
    def __init__(self, sort, cb):
        self.sort = sort; self.t = [Text(A(c, lambda i=i: cb(i), 'Sort by %s' % c.lower()), bold=True, linkcolour='#ffffff', hot='#ffffff', underline=False, nowrap=True) for i, (c, _) in enumerate(COLS)]

    def layout(self, cv, w):
        self.w = w; [t.layout(cv, 100) for t in self.t]; self.h = 24
        return self.h

    def cells(self, x):
        for cw, t in zip(columns(self.w), self.t):
            yield x, cw, t
            x += cw

    def draw(self, cv, cr, x, y):
        fill(cr, x, y, self.w, self.h, TABLEHEAD)
        for i, (cx, cw, t) in enumerate(self.cells(x)):
            if i: fill(cr, cx, y, 1, self.h, WHITE)
            t.draw(cv, cr, cx + 6, y + 5)
            if i == self.sort[0]:
                for j in range(4):
                    k = j if self.sort[1] else 3 - j; fill(cr, cx + 6 + t.tw + 15 + k, y + 10 + j, 7 - 2 * k, 1, WHITE)

    def targets(self, x, y):
        for cx, cw, t in self.cells(x):
            a = t.links()[0]; yield (cx, y, cw, self.h), a, t


class HistoryRow(Block):
    def __init__(self, r, alt, cb):
        self.r, self.alt = r, alt
        self.t = [Text(r['status']), Text(time.strftime('%A, %B %d, %Y %I:%M %p', time.localtime(r['when'])).replace(' 0', ' ') if r['when'] else ''), Text(A(r['title'], cb, 'See what was installed.')), Text(r['source'])]
        self._w = None

    def layout(self, cv, w):
        if w != self._w:
            self._w = self.w = w; self.h = max(t.layout(cv, cw - 17) for t, cw in zip(self.t, columns(w))) + 16
        return self.h

    def draw(self, cv, cr, x, y):
        fill(cr, x, y, self.w, self.h, TABLEALT if self.alt else WHITE); cx = x
        for t, cw in zip(self.t, columns(self.w)):
            fill(cr, cx, y, 1, self.h, TABLEHEAD); t.draw(cv, cr, cx + 8, y + 8); cx += cw
        fill(cr, x + self.w - 1, y, 1, self.h, TABLEHEAD); fill(cr, x, y + self.h - 1, self.w, 1, TABLEHEAD)

    def targets(self, x, y):
        yield from self.t[2].targets(x + sum(columns(self.w)[:2]) + 8, y + 8)


if __name__ == '__main__':
    GLib.set_prgname('paneless-windowsupdate')
    sys.exit(App().run(sys.argv))
