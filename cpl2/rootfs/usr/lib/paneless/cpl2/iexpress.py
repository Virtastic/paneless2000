"""IExpress Wizard (iexpress.exe, Start > Run): packs files into a self-extracting program for Windows, or into a cabinet.
The pages are the CD's templates 2000-2015; the work is done by /usr/lib/paneless/iexpress/package.py."""
import os
import sys
import threading

from cplbase import Gtk, Gdk, GLib, message, pixbuf, paint
from w2kdlg import DlgPage, Etched, mx, my
from wizard97 import enter, sized

sys.path.insert(0, '/usr/lib/paneless/iexpress')
import package  # noqa: E402
from appwiz import real_path, shown_path  # noqa: E402

TITLE = 'IExpress Wizard'
QUIT = 'Are you sure you want to quit the IExpress Wizard?'
AGAIN = 'Returning to the Welcome page will reset all the changes you have made.  Are you sure you want to continue?'
SED = ('IExpress Self Extraction Directive file (*.sed)', '*.sed')
EXE, CAB, TXT, INF = ('Executable Files (*.exe)', '*.exe'), ('Compressed Cabinet File (*.cab)', '*.cab'), ('Text Files (*.txt)', '*.txt'), ('INF Files (*.inf)', '*.inf')
ABOUT = {2148: 'Files will be expanded to a temporary folder. The files will then be used by the specified installation program.',
         2149: 'Files will be expanded to a folder specified by the user. These files can later be used by the client when installing a component such as a printer or video driver.',
         2150: 'Files will be compressed into a cabinet file (CAB).  Self-extracting functionality will not be included.'}
PURPOSE = {2148: package.INSTALL, 2149: package.EXTRACT, 2150: package.CAB}
WAY = {package.INSTALL: (2000, 2012, 2002, 2003, 2004, 2005, 2006, 2007, 2008, 2009, 2013, 2010, 2011),
       package.EXTRACT: (2000, 2012, 2002, 2003, 2004, 2005, 2008, 2009, 2010, 2011),
       package.CAB: (2000, 2012, 2005, 2014, 2015, 2010, 2011)}
LFN = ('This box should be left unchecked if the package is to be run on Windows 95 and you will be using an INF file during installation. '
       'Do you still want to continue?')
USAGE = ('Command syntax is incorrect!\n\nOptions: [/N [/Q]] <SED filename>\n\n/N: Build package now (SED Filename must be specified)\n/Q: Quiet mode when using /N')

css = Gtk.CssProvider()
css.load_from_data(b'label.iexpress-head { font-family: "MS Serif", "Liberation Serif", "Times New Roman", serif; font-weight: bold; font-size: 14pt; }')
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 2)


def named(path, ext):
    """what the user typed as a real path with its ending; '' when it is not a place on this computer"""
    t = path.strip().strip('"')
    if not t:
        return ''
    if not (t.startswith('/') or t.startswith('\\') or t[1:2] == ':'):
        t = os.path.join(os.path.expanduser('~'), t.replace('\\', '/'))
    t = real_path(t)
    if not os.path.isabs(t):
        return ''
    return t if not ext or os.path.splitext(t)[1] else t + ext


class Wizard(Gtk.Window):
    def __init__(self, sed='', now=False):
        super().__init__(title=TITLE)
        self.set_icon_name('iexpress')
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        self.set_resizable(False)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.connect('realize', lambda w: w.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE))
        self.p, self.pages, self.now, self.busy, self.done, self.direct = package.new(), {}, 0, False, False, now
        self.asked = False
        x0, y0 = mx(7), my(7)
        w, h = mx(276), my(148)
        width = w + 2 * x0
        root = Gtk.Fixed(); root.get_style_context().add_class('w97-face'); self.add(root)
        self.stack = Gtk.Stack(); self.stack.set_size_request(w, h); root.put(self.stack, x0, y0)
        line = y0 + h + my(4)
        e = Etched('horz'); e.set_size_request(w, 2); root.put(e, x0, line)
        self.back, self.next, self.cancel = sized('< _Back', self.go_back), sized('_Next >', self.go_next), sized('Cancel', self.leave)
        for b, right in ((self.cancel, 0), (self.next, 85), (self.back, 160)):
            root.put(b, width - x0 - 75 - right, line + my(6))
        pad = Gtk.Box(); pad.set_size_request(width, 1); root.put(pad, 0, line + my(6) + 23 + y0 - 1)
        for n in range(2000, 2016):
            self.stack.add_named(self.make(n), str(n))
        self.next.set_can_default(True)
        self.connect('key-press-event', self.key)
        self.connect('delete-event', lambda *_: self.leave() or True)
        self.connect('destroy', lambda *_: Gtk.main_quit())
        self.wire()
        if sed:
            self.pages[2000].text(2105, shown_path(sed)); self.pages[2000].check(2104, True)
        self.show_all()
        self.set_default(self.next)
        self.go(2000)

    def make(self, n):
        pic = pixbuf('iexpress-2200', 'bmp')

        def picture(c):
            a = Gtk.DrawingArea(); a.connect('draw', lambda w, cr: pic and paint(cr, 'iexpress-2200', 0, 0, 'bmp')); return a
        p = self.pages[n] = DlgPage('iexpress', n, custom={2100: picture})
        l = p.w[2101]
        l.get_style_context().add_class('iexpress-head')
        return p

    def wire(self):
        g = self.pages
        for n, cid, what, kind, save in ((2000, 2105, 'Open', SED, False), (2004, 2112, 'Open', TXT, False), (2009, 2127, 'Save As', EXE, True), (2010, 2130, 'Save As', SED, True),
                                         (2014, 2127, 'Save As', CAB, True), (2015, 2153, 'Save As', INF, True)):
            g[n].click(2102, lambda *_a, n=n, cid=cid, what=what, kind=kind, save=save: self.browse(n, cid, what, kind, save))
        # a field that belongs to a choice can be used while that is chosen
        for n, choice, ids in ((2000, 2104, (2105, 2102)), (2003, 2108, (2109,)), (2004, 2111, (2112, 2102)), (2008, 2125, (2126,)), (2010, 2128, (2130, 2102))):
            def look(*_a, n=n, choice=choice, ids=ids):
                for i in ids:
                    g[n].sensitive(i, g[n].check(choice))
            g[n].on(choice, 'toggled', look); look()
        for cid in ABOUT:
            g[2012].on(cid, 'toggled', lambda b, cid=cid: b.get_active() and g[2012].text(2143, ABOUT[cid]))
        g[2012].text(2143, ABOUT[2148])
        g[2013].on(2139, 'toggled', lambda b: g[2013].sensitive(2142, not b.get_active()))
        tv = g[2005].w[2113]
        for c in tv.get_columns():
            tv.remove_column(c)
        for i, (head, wide) in enumerate((('Filename', 110), ('Path', 150))):
            r = Gtk.CellRendererText()
            c = Gtk.TreeViewColumn(head, r, text=i); c.set_resizable(True); c.set_sizing(Gtk.TreeViewColumnSizing.FIXED); c.set_fixed_width(wide)
            tv.append_column(c)
        tv.get_selection().set_mode(Gtk.SelectionMode.MULTIPLE)
        tv.get_selection().connect('changed', lambda s: g[2005].sensitive(2115, s.count_selected_rows() > 0))
        tv.connect('key-press-event', lambda _t, ev: ev.keyval == Gdk.KEY_Delete and (self.take_out() or True))
        g[2005].sensitive(2115, False)
        g[2005].click(2114, lambda *_: self.put_in()); g[2005].click(2115, lambda *_: self.take_out())
        for n in (2009, 2014):
            g[n].on(2147, 'clicked', lambda b: b.get_active() and not self.filling and not self.ask(LFN) and b.set_active(False))
        g[2014].combo(2151, [('0', 'None'), ('2048', '2KB'), ('4096', '4KB'), ('6144', '6KB')], '0')
        g[2014].sensitive(2152, False)                             # several cabinets of one size: not made here
        g[2011].hide(2132)
        g[2011].w[2134].set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.fill()

    filling = False

    # ---- the package and the pages
    def fill(self):
        """the pages from self.p"""
        self.filling = True
        g, p = self.pages, self.p
        for cid, what in PURPOSE.items():
            if p['purpose'] == what:
                g[2012].check(cid, True)
        g[2002].text(2106, p['title'])
        for n, no, yes, cid, v in ((2003, 2107, 2108, 2109, p['prompt']), (2004, 2110, 2111, 2112, p['license'] and shown_path(p['license'])), (2008, 2124, 2125, 2126, p['finish'])):
            g[n].check(yes if v else no, True); g[n].text(cid, v)
        self.list()
        for cid, k in ((2145, 'run'), (2146, 'post')):
            g[2006].w[cid].get_child().set_text(p[k])
        g[2007].check(2120 + p['show'], True)
        for n in (2009, 2014):
            g[n].text(2127, shown_path(p['target']) if p['target'] else ''); g[n].check(2147, p['long'])
        g[2009].check(2144, p['hide'])
        g[2013].check({'N': 2139, 'A': 2140, 'I': 2141}[p['reboot']], True); g[2013].check(2142, p['silent']); g[2013].sensitive(2142, p['reboot'] != 'N')
        g[2014].w[2151].set_active_id(str(p['reserve']))
        g[2015].text(2153, shown_path(p['inf']) if p['inf'] else ''); g[2015].text(2154, p['label'])
        self.filling = False

    def list(self):
        s = self.pages[2005].w[2113].get_model(); s.clear()
        for f in self.p['files']:
            s.append([os.path.basename(f), shown_path(os.path.dirname(f)), f])

    def put_in(self):
        d = Gtk.FileChooserDialog(title='Open', transient_for=self, action=Gtk.FileChooserAction.OPEN)
        d.add_buttons('Cancel', Gtk.ResponseType.CANCEL, '_Open', Gtk.ResponseType.ACCEPT)
        d.set_select_multiple(True)
        new = d.get_filenames() if d.run() == Gtk.ResponseType.ACCEPT else []
        d.destroy()
        for f in new:
            if os.path.basename(f).lower() in {os.path.basename(x).lower() for x in self.p['files']}:
                self.say("A file with the name '%s' already exists in the list." % os.path.basename(f))
            elif os.path.isfile(f):
                self.p['files'].append(f)
        self.list()

    def take_out(self):
        m, rows = self.pages[2005].w[2113].get_selection().get_selected_rows()
        gone = {m[r][2] for r in rows}
        self.p['files'] = [f for f in self.p['files'] if f not in gone]
        self.list()

    def browse(self, n, cid, title, kind, save):
        d = Gtk.FileChooserDialog(title=title, transient_for=self, action=Gtk.FileChooserAction.SAVE if save else Gtk.FileChooserAction.OPEN)
        d.add_buttons('Cancel', Gtk.ResponseType.CANCEL, '_Save' if save else '_Open', Gtk.ResponseType.ACCEPT)
        for name, pat in (kind, ('All Files (*.*)', '*')):
            f = Gtk.FileFilter(); f.set_name(name); f.add_pattern(pat); f.add_pattern(pat.upper()); d.add_filter(f)
        was = named(self.pages[n].text(cid), '')
        if was and os.path.isdir(os.path.dirname(was)):
            d.set_current_folder(os.path.dirname(was))
            save and d.set_current_name(os.path.basename(was))
        f = d.get_filename() if d.run() == Gtk.ResponseType.ACCEPT else None
        d.destroy()
        if f:
            self.pages[n].text(cid, shown_path(f if not save or os.path.splitext(f)[1] else f + kind[1][1:]))

    # ---- going through
    def say(self, text, kind=Gtk.MessageType.WARNING):
        message(self, text, kind, TITLE)

    def ask(self, text):
        d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.YES_NO, text=text)
        d.set_title(TITLE)
        a = d.run(); d.destroy()
        return a == Gtk.ResponseType.YES

    def way(self):
        if self.now == 2001 or self.direct:
            return (2000, 2001, 2011)
        return WAY[self.p['purpose']]

    def go(self, n):
        self.now = n
        self.stack.set_visible_child_name(str(n))
        if n == 2006:
            for cid in (2145, 2146):
                e = self.pages[2006].w[cid].get_child(); was = e.get_text()
                self.pages[2006].combo(cid, ([package.NONE] if cid == 2146 else []) + sorted((os.path.basename(f) for f in self.p['files']), key=str.lower))
                e.set_text(was or (package.NONE if cid == 2146 else ''))
        if n == 2010 and not self.pages[2010].text(2130) and self.p['target']:
            self.pages[2010].text(2130, shown_path(os.path.splitext(self.p['target'])[0] + '.SED'))
        self.look()
        first = {2000: 2103, 2001: 2136, 2002: 2106, 2005: 2114, 2006: 2145, 2009: 2127, 2012: 2148, 2014: 2127, 2015: 2153}.get(n)
        w = self.pages[n].w.get(first)
        if isinstance(w, Gtk.RadioButton):
            w = next((x for x in w.get_group() if x.get_active()), w)
        w = w.get_child() if isinstance(w, Gtk.ComboBox) else w or self.next
        w.grab_focus()

    def look(self):
        last = self.now == 2011
        self.next.set_label('Finish' if self.done else '_Next >')
        self.back.set_sensitive(self.now != 2000 and not self.busy and not self.done)
        self.next.set_sensitive(not self.busy)
        self.cancel.set_sensitive(not self.busy and not self.done)
        for cid, on in ((2131, not self.done), (2132, last and self.done)):
            o = self.pages[2011].outer[cid]; o.set_no_show_all(not on); o.set_visible(on)
        g = self.get_window()
        g and g.set_cursor(Gdk.Cursor.new_from_name(self.get_display(), 'wait') if self.busy else None)

    def go_back(self):
        w = self.way() if self.now != 2011 or not self.pages[2001].check(2136) or not self.direct else (2000, 2001, 2011)
        n = w[w.index(self.now) - 1] if self.now in w else 2000
        if self.now == 2012 and self.pages[2000].check(2104):
            n = 2001
        if n == 2000:
            if self.now != 2001 and self.changed() and not self.ask(AGAIN):
                return
            self.p = package.new(); self.fill(); self.pages[2010].text(2130, '')
        self.direct = False
        self.go(n)

    def changed(self):
        return bool(self.p['files'] or self.p['title'] or self.p['target'])

    def go_next(self):
        if self.busy or not self.next.get_sensitive():
            return None
        if self.done:
            return self.destroy()
        n = self.now
        why = getattr(self, 'leave_%d' % n, lambda: None)()
        if why:
            why is not True and self.say(why)
            return None
        if n == 2011:
            return self.build()
        if n == 2000:
            return self.go(2001 if self.pages[2000].check(2104) else 2012)
        if n == 2001:
            self.direct = self.pages[2001].check(2136)
            return self.go(2011 if self.direct else 2012)
        w = self.way()
        return self.go(w[w.index(n) + 1])

    def leave_2000(self):
        if self.pages[2000].check(2103):
            return None
        f = named(self.pages[2000].text(2105), '.sed')
        if not f or not os.path.isfile(f):
            return 'The IExpress Self Extraction Directive file (SED) you specified does not exist.  To create a new one, select Create New Self Extraction Directive file.'
        try:
            self.p = package.read_sed(f, real_path)
        except package.Bad as e:
            return str(e)
        except (OSError, UnicodeError, ValueError):
            return 'Error opening the IExpress Self Extraction Directive file.'
        self.fill(); self.pages[2010].text(2130, shown_path(f))
        return None

    def leave_2012(self):
        self.p['purpose'] = next(v for c, v in PURPOSE.items() if self.pages[2012].check(c))

    def leave_2002(self):
        self.p['title'] = self.pages[2002].text(2106).strip()
        return None if self.p['title'] else 'You must specify a package title.'

    def leave_2003(self):
        g = self.pages[2003]
        self.p['prompt'] = g.text(2109).strip() if g.check(2108) else ''
        return "You must specify a Prompt unless you select 'No prompt'" if g.check(2108) and not self.p['prompt'] else None

    def leave_2004(self):
        g = self.pages[2004]
        self.p['license'] = ''
        if g.check(2111):
            f = named(g.text(2112), '')
            if not g.text(2112).strip():
                return 'You must specify a license file unless you select No License.'
            if not f or not os.path.isfile(f):
                return 'The license file you specified does not exist.'
            self.p['license'] = f
        return None

    def leave_2005(self):
        return None if self.p['files'] else 'You must add some files to the package.'

    def leave_2006(self):
        g = self.pages[2006]
        self.p['run'], self.p['post'] = (g.w[c].get_child().get_text().strip() for c in (2145, 2146))
        self.p['post'] = '' if self.p['post'] == package.NONE else self.p['post']
        return None if self.p['run'] and self.p['run'] != package.NONE else 'You must specify a custom command or select a file from the list.'.replace('specify', 'enter')

    def leave_2007(self):
        self.p['show'] = next(c for c in range(4) if self.pages[2007].check(2120 + c))

    def leave_2008(self):
        g = self.pages[2008]
        self.p['finish'] = g.text(2126).strip() if g.check(2125) else ''
        return 'You must specify a finished message unless you select No Message.' if g.check(2125) and not self.p['finish'] else None

    def target(self, n, ext):
        g = self.pages[n]
        f = named(g.text(2127), ext)
        if not g.text(2127).strip():
            return 'You must specify a target filename.'
        if not f or not os.path.isdir(os.path.dirname(f)):
            return "The folder '%s' does not exist." % shown_path(os.path.dirname(f) if f else g.text(2127))
        if os.path.realpath(f) in {os.path.realpath(x) for x in self.p['files']}:
            return "Could not create the target file '%s'.  It is one of the files of the package." % shown_path(f)
        if os.path.isdir(f):
            return 'You must specify a target filename.'
        if f != self.p['target'] and os.path.exists(f) and not self.ask('%s already exists.\nDo you want to replace it?' % shown_path(f)):
            return True
        self.p['target'], self.p['long'] = f, g.check(2147)
        g.text(2127, shown_path(f))
        return None

    def leave_2009(self):
        self.p['hide'] = self.pages[2009].check(2144)
        return self.target(2009, '.EXE')

    def leave_2013(self):
        g = self.pages[2013]
        self.p['reboot'] = 'N' if g.check(2139) else 'A' if g.check(2140) else 'I'
        self.p['silent'] = g.check(2142) and self.p['reboot'] != 'N'

    def leave_2014(self):
        why = self.target(2014, '.CAB')
        if why:
            return why
        self.p['reserve'] = int(self.pages[2014].w[2151].get_active_id() or 0)
        n = os.path.basename(self.p['target'])
        if package.short(n, set()) != n:
            return 'You cannot use a long filename for the CAB file. Please use a 8.3 name for your target cabinet name.'
        if not self.pages[2015].text(2153):
            self.pages[2015].text(2153, shown_path(os.path.splitext(self.p['target'])[0] + '.INF'))
        return None

    def leave_2015(self):
        g = self.pages[2015]
        f = named(g.text(2153), '.INF')
        if not f or not os.path.isdir(os.path.dirname(f)):
            return 'You must specify a target filename.'
        self.p['inf'], self.p['label'] = f, g.text(2154).strip()
        return None

    def leave_2010(self):
        g = self.pages[2010]
        if g.check(2129):
            return None
        f = named(g.text(2130), '.SED')
        if not f:
            return "You must specify a filename to save or select Don't Save."
        if os.path.exists(f) and not self.ask('The SED file: %s exists.  Do you want to overwrite it?' % shown_path(f)):
            return True
        try:
            package.write_sed(f, self.p, shown_path)
        except OSError:
            return 'Error writing Self Extraction Directive file.'
        return None

    # ---- making it
    def note(self, text):
        b = self.pages[2011].w[2134].get_buffer()
        b.insert(b.get_end_iter(), text + '\n')
        self.pages[2011].w[2134].scroll_to_iter(b.get_end_iter(), 0, False, 0, 0)
        return False

    def build(self):
        self.busy = True
        self.pages[2011].w[2134].get_buffer().set_text('')
        self.look()

        def step(f):
            GLib.idle_add(self.note, '  ' + shown_path(f))

        def phase(n):
            GLib.idle_add(self.note, 'Creating CAB file.  Please wait...' if n == 1 else 'Creating the package...')

        def run():
            try:
                package.make(dict(self.p), step, phase); why = ''
            except package.Bad as e:
                why = str(e)
            except Exception:                                      # noqa: BLE001 - a full disk, no right to write there
                why = 'Error creating Package.'
            GLib.idle_add(self.made, why)
        threading.Thread(target=run, daemon=True).start()

    def made(self, why):
        self.busy, self.done = False, not why
        self.note(why or 'Done!')
        self.look()
        if why:
            self.say(why, Gtk.MessageType.ERROR)
        self.next.grab_focus()
        return False

    def leave(self):
        if self.busy:
            return
        if self.done or self.ask(QUIT):
            self.destroy()

    def key(self, w, ev):
        if ev.keyval == Gdk.KEY_Escape:
            self.leave()
            return True
        return enter(w, ev)


def show(*args):
    flags = {a.upper() for a in args if a[:1] == '/' and len(a) == 2 and not os.path.exists(a)}
    files = [a for a in args if not (a[:1] == '/' and len(a) == 2 and not os.path.exists(a))]
    if flags - {'/N', '/Q', '/M'} or len(files) > 1 or ('/N' in flags and not files):
        message(None, USAGE, Gtk.MessageType.ERROR, TITLE)
        return None
    sed = named(files[0], '.sed') if files else ''
    if '/N' not in flags:
        return Wizard(sed)
    try:
        package.make(package.read_sed(sed, real_path))
    except (package.Bad, OSError, ValueError) as e:
        why = str(e) if isinstance(e, package.Bad) else 'Error opening the IExpress Self Extraction Directive file.'
        if '/Q' not in flags:
            message(None, why, Gtk.MessageType.ERROR, TITLE)
        sys.exit(1)
    if '/Q' not in flags:
        message(None, 'Your package has been created.', Gtk.MessageType.INFO, TITLE)
    return None
