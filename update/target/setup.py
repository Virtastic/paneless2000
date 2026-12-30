#!/usr/bin/python3 -I
"""The wizard of an update: Windows 2000's Service Pack Setup (update.exe), see refs/ in the project. Runs as the user; the engine does the work.
  setup               install (opened by the update file, "engine launch")
  setup --remove N    Add/Remove Programs: take release N back
  setup --page NAME   show one page and do nothing (pictures): extract welcome options progress done error removed"""
import json, os, re, signal, socket, subprocess, sys, threading, time
sys.dont_write_bytecode = True
import gi
gi.require_version('Gtk', '3.0'); gi.require_version('Gdk', '3.0')
from gi.repository import Gtk, Gdk, GdkPixbuf, GLib, Pango                              # noqa: E402

ART, ENGINE, SOCK = os.environ.get('W2K_ART', '/usr/share/paneless/update'), '/usr/lib/paneless/update/engine', '/run/paneless-update/sock'
W, H, STRIP = 497, 361, 314                                     # client area, top of the button strip
FACE, SHADOW, WHITE, NAVY = (212, 208, 200), (128, 128, 128), (255, 255, 255), (10, 36, 106)
CSS = b'.w2k button { min-width: 0; min-height: 0; padding: 0 2px; }'
HELP = {'welcome': 'Setup updates the files of Windows 2000 on this computer. Your documents, programs, accounts and settings are not changed.\n\nTo continue, click Next. To leave Setup without changing anything, click Cancel.',
        'options': 'If you archive the files, you can remove this update later: open Control Panel, double-click Add/Remove Programs, click the update, and then click Change/Remove.\n\nIf you do not archive the files, less space is used on drive C, but the update cannot be removed.',
        'progress': 'Setup is working. You can click Cancel until Setup begins to replace files. If the computer loses power while files are being replaced, Setup continues when the computer starts again.',
        'done': 'The new files are used after Windows has been restarted. You can go on working and restart later.', 'error': 'What Setup did is recorded in the file C:\\WINNT\\svcpack.log.'}


def fill(cr, x, y, w, h, c): cr.set_source_rgb(*(v / 255 for v in c)); cr.rectangle(x, y, w, h); cr.fill()
def etched(cr, y): fill(cr, 0, y, W, 1, SHADOW); fill(cr, 0, y + 1, W, 1, WHITE)
def surface(name):
    two = os.environ.get('GDK_SCALE', '1') == '2'
    try: return Gdk.cairo_surface_create_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file('%s/%s%s.png' % (ART, name, '@2' if two else '')), 2 if two else 1, None)
    except GLib.Error: return None


def paint(cr, name, x, y):
    s = surface(name)
    if s: cr.set_source_surface(s, x, y); cr.paint()


def label(text='', w=None, size=None, bold=False):
    l = Gtk.Label(xalign=0, yalign=0); a = GLib.markup_escape_text(text)
    if bold: l.set_markup('<b>%s</b>' % a)
    elif size: l.set_markup('<span font_family="PANELESS Verdana 16,Verdana" weight="bold" size="%d">%s</span>' % (size * 1024, a))
    else: l.set_text(text)
    if w: l.set_line_wrap(True); l.set_line_wrap_mode(Pango.WrapMode.WORD); l.set_max_width_chars(1); l.set_size_request(w, -1)
    return l


class Bar(Gtk.DrawingArea):
    frac = 0
    def __init__(self): super().__init__(); self.connect('draw', self.draw)
    def set(self, f): self.frac = max(0, min(1, f)); self.queue_draw()
    def draw(self, w, cr):
        a, b = w.get_allocated_width(), w.get_allocated_height()
        fill(cr, 0, 0, a, b, FACE); fill(cr, 0, 0, a, 1, SHADOW); fill(cr, 0, 0, 1, b, SHADOW); fill(cr, 0, b - 1, a, 1, WHITE); fill(cr, a - 1, 0, 1, b, WHITE)
        if self.frac: fill(cr, 2, 2, round((a - 4) * self.frac), b - 4, NAVY)


class Group(Gtk.DrawingArea):
    """Group box"""
    def __init__(self, text): super().__init__(); self.lay = self.create_pango_layout(text); self.connect('draw', self.draw)
    def draw(self, w, cr):
        a, b, t = w.get_allocated_width(), w.get_allocated_height(), 6
        for o, c in ((1, WHITE), (0, SHADOW)):
            fill(cr, o, t + o, a - 1, 1, c); fill(cr, o, b - 2 + o, a - 1, 1, c); fill(cr, o, t + o, 1, b - t - 2, c); fill(cr, a - 2 + o, t + o, 1, b - t - 1, c)
        fill(cr, 7, 0, self.lay.get_pixel_size()[0] + 4, 13, FACE); cr.set_source_rgb(0, 0, 0); cr.move_to(9, 0)
        from gi.repository import PangoCairo; PangoCairo.show_layout(cr, self.lay)


class Page(Gtk.Overlay):
    def __init__(self, outer, title=''):
        super().__init__(); da = Gtk.DrawingArea(); da.set_size_request(W, STRIP + 2); da.connect('draw', self.draw); self.add(da); self.fx = Gtk.Fixed(); self.add_overlay(self.fx); self.outer = outer
        for i, l in enumerate(title.split('\n')): self.at(label(l, size=12) if outer else label(l, bold=True), 170 if outer else 22, 15 + 18 * i if outer else 12)
    def at(self, w, x, y, a=-1, b=-1):
        if a > 0 or b > 0: w.set_size_request(a, b)
        self.fx.put(w, x, y); return w
    def draw(self, w, cr):
        fill(cr, 0, 0, W, STRIP, WHITE if self.outer else FACE)
        if self.outer: paint(cr, 'watermark', 0, 0)
        else: fill(cr, 0, 0, W, 57, WHITE); etched(cr, 57); paint(cr, 'header', 443, 4)
        etched(cr, STRIP)


def message(parent, title, text, kind='ERROR', buttons='OK', default=None):
    d = Gtk.MessageDialog(transient_for=parent, modal=True, message_type=getattr(Gtk.MessageType, kind), buttons=getattr(Gtk.ButtonsType, buttons), title=title, text=text)
    if default: d.set_default_response(default)
    r = d.run(); d.destroy(); return r


def dialogish(w):
    """Only the Close box, and to the front as a program that was just opened."""
    g = w.get_window()
    if g: g.set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE)


def front(w):
    try:
        gi.require_version('GdkX11', '3.0'); from gi.repository import GdkX11
        w.present_with_time(GdkX11.x11_get_server_time(w.get_window()))
    except (ImportError, ValueError, TypeError): w.present()


class Extract(Gtk.Window):
    """update.exe's own unpacking box: here the check of every file against its checksum."""
    def __init__(self, on_close):
        super().__init__(title='Extracting Files'); self.set_resizable(False); self.set_position(Gtk.WindowPosition.CENTER); self.set_type_hint(Gdk.WindowTypeHint.DIALOG); self.get_style_context().add_class('w2k')
        self.connect('delete-event', lambda *_: on_close() or True); self.connect('realize', dialogish); fx = Gtk.Fixed(); fx.set_size_request(329, 98); self.add(fx)
        fx.put(label('Extracting File:'), 12, 16); fx.put(label('To Directory:'), 12, 33); self.f = label(''); self.f.set_ellipsize(Pango.EllipsizeMode.END); self.f.set_size_request(215, -1); fx.put(self.f, 102, 16)
        fx.put(label('C:\\WINNT\\ServicePackFiles'), 102, 33); self.bar = Bar(); self.bar.set_size_request(308, 21); fx.put(self.bar, 12, 63)


class Wizard(Gtk.Window):
    def __init__(self, name, remove=None):
        self.name_, self.remove = name, remove; self.what = 'Removal' if remove else 'Setup'
        super().__init__(title='Windows 2000 %s %s Wizard' % (name, self.what)); self.set_resizable(False); self.set_position(Gtk.WindowPosition.CENTER); self.set_type_hint(Gdk.WindowTypeHint.DIALOG); self.get_style_context().add_class('w2k')
        try: self.set_icon(GdkPixbuf.Pixbuf.new_from_file(ART + '/setup.png'))
        except GLib.Error: pass
        self.connect('delete-event', lambda *_: self.on_cancel() or True); self.connect('realize', dialogish)
        ov = Gtk.Overlay(); self.add(ov); da = Gtk.DrawingArea(); da.set_size_request(W, H); da.connect('draw', lambda w, cr: fill(cr, 0, 0, W, H, FACE)); ov.add(da); fx = Gtk.Fixed(); ov.add_overlay(fx)
        self.stack = Gtk.Stack(); fx.put(self.stack, 0, 0); self.b = {}
        for k, t, x in (('back', '< _Back', 166), ('next', '_Next >', 241), ('cancel', 'Cancel', 326), ('help', 'Help', 412)):
            b = Gtk.Button.new_with_mnemonic(t); b.set_size_request(75, 23); b.set_can_default(True); b.connect('clicked', lambda _, k=k: getattr(self, 'on_' + k)()); fx.put(b, x, 328); self.b[k] = b
        self.cur = None; self.busy = False; self.can_cancel = True; self.sock = None; self.pages()

    def pages(self):
        n, X = self.name_, 170; three = lambda a: '%s\nWindows 2000\n%s %s Wizard' % (a, n, self.what)
        p = Page(True, three('Welcome to the')); y = 105
        if self.remove:
            p.at(label('This wizard removes %s and puts back the files that were on this computer before.' % n, 300), X, y); p.at(label('Before you continue, close all open programs.', 300), X, y + 39)
        else:
            p.at(label('Before you install this update, we recommend that you:'), X, y); p.at(label('- Back up your system'), 211, y + 26); p.at(label('- Close all open programs'), 211, y + 52)
        p.at(label('To complete this %s, Windows might require restarting after you finish this wizard.' % ('removal' if self.remove else 'installation'), 300), X, 196); p.at(label('To continue, click Next.'), X, 235); self.stack.add_named(p, 'welcome')
        p = Page(False, 'Select Options'); p.at(label('You can choose to archive current system files and drivers. If you archive these files, you can uninstall the update at a later date.', 400), 38, 76)
        self.keep = Gtk.RadioButton.new_with_mnemonic(None, '_Archive Files'); self.nokeep = Gtk.RadioButton.new_with_mnemonic_from_widget(self.keep, '_Do Not Archive Files'); p.at(self.keep, 60, 126); p.at(self.nokeep, 60, 178)
        p.at(label('Archive the current files so that this update can be removed with Add/Remove Programs.', 370), 78, 145); p.at(label('Use less space on drive C. This update cannot be removed later.', 370), 78, 197); self.stack.add_named(p, 'options')
        p = Page(False, 'Updating Your System' if not self.remove else 'Removing the Update'); ic = Gtk.DrawingArea(); ic.connect('draw', lambda w, cr: paint(cr, 'setup', 0, 0)); p.at(ic, 40, 85, 32, 32)
        p.at(label('Please wait while setup inspects your current configuration, archives your current files and updates your files.' if not self.remove else 'Please wait while setup puts back the files that were archived.', 330), 104, 81)
        self.phase = p.at(label('Inspecting your current configuration'), 110, 138); self.bar = p.at(Bar(), 110, 171, 263, 23); p.at(Group('Details'), 61, 214, 377, 80)
        self.detail = p.at(label('Inspecting:'), 79, 235); self.detail.set_ellipsize(Pango.EllipsizeMode.END); self.detail.set_size_request(340, -1); self.stack.add_named(p, 'progress')
        p = Page(True, three('Completing the')); self.donetext = p.at(label('You have successfully completed the %s %s Wizard.\n\nTo apply the changes, the wizard has to restart Windows. To restart Windows automatically, click Finish.\n\n'
            'If you want to restart later, select the Do not restart now check box, and then click Finish.' % (n, self.what), 285), X, 105); self.later = Gtk.CheckButton.new_with_mnemonic('_Do not restart now'); self.later_y = 263; p.at(self.later, 188, 263); self.stack.add_named(p, 'done')
        p = Page(True, three('Completing the')); self.err = p.at(label('', 300), X, 105); self.stack.add_named(p, 'error')

    def show(self, page):
        self.cur = page; self.show_all(); self.stack.set_visible_child_name(page); b = self.b
        b['back'].set_sensitive(page == 'options'); b['cancel'].set_sensitive(page in ('welcome', 'options') or page == 'progress' and self.can_cancel)
        b['next'].set_label('_Next >' if page in ('welcome', 'options') else 'Finish'); b['next'].set_use_underline(True); b['next'].set_sensitive(page != 'progress')
        f = b['next'] if page != 'progress' else b['cancel'] if self.can_cancel else b['help']; f.grab_default(); f.grab_focus()

    # -- buttons
    def on_help(self): message(self, self.get_title(), HELP.get(self.cur, HELP['welcome']), 'INFO')
    def on_back(self): self.show('welcome')
    def on_next(self):
        if self.cur == 'welcome' and not self.remove: self.show('options')
        elif self.cur in ('welcome', 'options'):
            self.show('progress'); self.busy = True
            if self.remove: threading.Thread(target=self.ask_admin, daemon=True).start()
            elif self.sock: self.say('start archive' if self.keep.get_active() else 'start')
        elif self.cur == 'done' and not self.later.get_active():
            self.hide(); subprocess.Popen(['xfce4-session-logout', '--reboot'], start_new_session=True); Gtk.main_quit()
        else: self.leave()

    def on_cancel(self):
        if self.cur in ('done', 'error'): return self.leave()
        if self.cur == 'progress' and not self.can_cancel: return
        if message(self, self.get_title(), 'Are you sure you want to cancel?', 'QUESTION', 'YES_NO', Gtk.ResponseType.NO) != Gtk.ResponseType.YES: return
        if self.cur != 'progress': return self.leave()
        if self.can_cancel: self.b['cancel'].set_sensitive(False); self.say('cancel')        # the engine answers "cancelled", or goes on if it was too late

    def leave(self): self.say('bye'); GLib.timeout_add(200, Gtk.main_quit)

    # -- engine
    def say(self, text):
        try: self.sock.sendall((text + '\n').encode())
        except (OSError, AttributeError): pass

    def connect_engine(self, first, wait=90):
        """Reader thread. If the engine is cut off while it works, systemd starts it again and it goes on: so do we."""
        told = False; end = time.time() + wait
        while time.time() < end:
            try: s = socket.socket(socket.AF_UNIX); s.connect(SOCK)
            except OSError: s.close(); time.sleep(.3); continue
            self.sock = s
            if not told and first: s.sendall((first + '\n').encode()); told = True
            try:
                for line in s.makefile('r'): GLib.idle_add(self.on_message, json.loads(line)); end = time.time() + wait
            except (OSError, ValueError): pass
            if not self.busy: return
            time.sleep(.5)
        if self.busy: GLib.idle_add(self.on_message, {'type': 'error', 'text': 'Setup does not answer. Restart the computer: Setup then finishes its work or puts back your files.'})

    def ask_admin(self):
        rc = subprocess.run(['pkexec', ENGINE, 'launch', '--no-window'], stdin=subprocess.DEVNULL, capture_output=True).returncode
        if rc:
            GLib.idle_add(lambda: (setattr(self, 'busy', False), self.show('welcome'), rc != 126 and message(self, self.get_title(), 'You must be an administrator to remove this update.'))); return
        self.connect_engine('undo %d' % self.remove)

    def on_message(self, m):
        t = m['type']
        if t == 'progress' and self.cur == 'progress': self.phase.set_text(m['title']); self.bar.set(m['pct'] / 100); self.detail.set_text(m['detail'] or self.detail.get_text())
        elif t == 'nocancel': self.can_cancel = False; self.cur == 'progress' and self.show('progress')
        elif t == 'cancelled': self.busy = False; Gtk.main_quit()
        elif t == 'error': self.failed(m['text'])
        elif t == 'done':
            self.busy = False
            if not m['ok']: self.failed('Setup could not install the update and has put back your files. See C:\\WINNT\\svcpack.log.')
            else:
                if m.get('kept'): self.donetext.set_text(self.donetext.get_text() + '\n\n%d file%s that you changed %s kept.' % (len(m['kept']), '' if len(m['kept']) == 1 else 's', 'was' if len(m['kept']) == 1 else 'were'))
                self.show('done')
        return False

    def failed(self, text): self.busy = False; self.err.set_text('The %s %s Wizard did not finish.\n\n%s\n\nTo close this wizard, click Finish.' % (self.name_, self.what, text)); self.show('error')


def close_installer():
    """The package was opened with the setup wizard for programs: its last page would only be in the way."""
    pid = os.environ.get('W2K_FROM', '')
    try:
        if pid.isdigit() and any(w in open('/proc/%s/cmdline' % pid, 'rb').read() for w in (b'paneless-pkgsetup', b'ment' b'2k-pkgsetup')): os.kill(int(pid), signal.SIGTERM)
    except OSError: pass


def install(name):
    """Extracting Files, then the wizard."""
    wiz = Wizard(name); box = Extract(lambda: (wiz.say('cancel'), wiz.say('bye'))); state = {'ready': False}; direct = wiz.on_message
    def first(m):
        if state['ready']: return direct(m)
        if m['type'] == 'progress': box.bar.set(m['pct'] / 100); box.f.set_text(m['detail'])
        elif m['type'] == 'ready': state['ready'] = True; close_installer(); box.destroy(); wiz.busy = False; wiz.show('welcome'); front(wiz)
        elif m['type'] == 'error': close_installer(); box.hide(); message(None, wiz.get_title(), m['text']); wiz.say('bye'); GLib.timeout_add(200, Gtk.main_quit)
        elif m['type'] in ('nocancel', 'done'): state['ready'] = True; box.destroy(); wiz.show('progress'); return direct(m)          # opened again while an earlier run is going on
        elif m['type'] == 'cancelled': Gtk.main_quit()
        return False
    wiz.on_message = first; wiz.busy = True; box.show_all(); front(box); threading.Thread(target=wiz.connect_engine, args=('info',), daemon=True).start()


def main(a):
    for css in (None, CSS):
        try:
            if css is None: sys.path[:0] = ['/usr/lib/paneless/cpl2', '/usr/lib/ment' '2k/cpl2']; import cplbase; css = cplbase.cpl.CSS
            p = Gtk.CssProvider(); p.load_from_data(css); Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), p, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        except Exception: pass
    name = dict(re.findall(r'^(\w+)=(.*)$', open(ART + '/about').read(), re.M)).get('NAME', 'Update') if os.path.exists(ART + '/about') else 'Update'
    if a[:1] == ['--page']:
        if a[1] == 'extract': b = Extract(Gtk.main_quit); b.f.set_text('i386\\EXPLORER.EXE'); b.bar.set(.04); b.show_all(); front(b)
        else:
            w = Wizard(name, 2 if a[1].startswith('remov') else None); w.say = lambda *_: None; pg = {'removed': 'done', 'remove': 'welcome', 'removing': 'progress'}.get(a[1], a[1]); w.on_message({'type': 'progress'} if pg != 'progress' else {'type': 'x'})
            if pg == 'progress': w.show(pg); w.on_message({'type': 'progress', 'title': 'Installing files' if a[1] == pg else 'Restoring files', 'pct': 37, 'detail': 'Installing file EXPLORER.EXE' if a[1] == pg else 'Restoring file EXPLORER.EXE'})
            elif pg == 'error': w.failed('There is not enough free space on drive C.')
            else: w.show(pg)
            front(w)
    elif a[:1] == ['--remove'] and len(a) == 2 and a[1].isdigit():
        inst = json.load(open('/var/lib/paneless/update/installed.json')); me = next((x for x in inst if x['release'] == int(a[1])), None)
        if not me: return 1
        w = Wizard(me['name'], int(a[1])); w.show('welcome'); front(w)
        if me is not inst[-1] or not me['archive']: message(w, w.get_title(), 'The files that are needed to remove this update were not archived.' if not me['archive'] else 'A later update is installed. Remove %s first.' % inst[-1]['name']); return 1
    elif a == ['--failed']:
        d = json.load(open('/var/lib/paneless/update/failed')); time.sleep(4)
        message(None, 'Windows 2000 %s Setup Wizard' % d['name'], 'The installation of %s was interrupted and could not be completed. %s' % (d['name'], 'Setup has put back your files. To install the update, open its file again.'
                if d['undo'] else 'Some files could not be put back. Open the update again to repair them. See C:\\WINNT\\svcpack.log.'), 'WARNING'); return 0
    elif not a: install(name)
    else: print(__doc__); return 2
    Gtk.main(); return 0


if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
