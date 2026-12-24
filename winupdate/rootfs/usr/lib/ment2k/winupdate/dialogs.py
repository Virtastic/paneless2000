# MENT2K Windows Update - the separate windows: message boxes, the download-and-install window, licence
# agreement, details of an update, removal question, restart question. Sizes from the site's dialog styles.
import time
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gdk, GLib, Pango
from page import *
from group import size_text

WEB = ' -- Web Page Dialog'


class Dialog(Gtk.Dialog):
    """modal, not resizable, no taskbar button; a canvas fills it"""
    def __init__(self, parent, title, w, h, bg=FACE):
        super().__init__(title=title, transient_for=parent, modal=True)
        self.set_resizable(False); self.set_skip_taskbar_hint(True); self.set_type_hint(Gdk.WindowTypeHint.DIALOG); self.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)
        self.get_action_area().set_no_show_all(True); self.get_action_area().hide()
        self.area = self.get_content_area(); self.area.set_border_width(0); self.area.set_spacing(0)
        self.cv = Canvas(bg); self.cv.set_size_request(w, h); self.w = w
        self.area.pack_start(self.cv, True, True, 0); self.get_style_context().add_class('wu-dialog'); self.get_style_context().add_class('ment2k-no-letter-keys')
        self.connect('key-press-event', self._esc)

    def _esc(self, w, ev):
        if ev.keyval == Gdk.KEY_Escape:
            self.response(Gtk.ResponseType.CANCEL)
            return True
        return False

    def fit(self, block, minh=0):
        self.cv.set(block); self.cv.set_size_request(self.w, max(minh, block.layout(self.cv, self.w)))

    def focus(self, b):
        self.cv.focused, self.cv.show_focus = b, True; self.cv.grab_focus()


def message(parent, title, text, icon='info', buttons=('OK',), default=0):
    """Win2K message box: 32 px icon, text, centred 75x23 buttons. Returns the button text (Cancel/No/last when closed)."""
    from ment2k_words import plain
    text = plain(text)
    lo = Gtk.Label().create_pango_layout(plain(text)); fd = Pango.FontDescription('Tahoma'); fd.set_absolute_size(11 * Pango.SCALE); lo.set_font_description(fd)
    m = Gdk.Display.get_default().get_primary_monitor() or Gdk.Display.get_default().get_monitor(0)      # Windows wraps at 5/8 of the screen
    tw = min(m.get_geometry().width * 5 // 8, lo.get_pixel_size()[0] + 4); w = max(tw + 65, 86 * len(buttons) + 30)
    d = Dialog(parent, title, w, 10); out = []
    bs = [Button(b, lambda b=b: (out.append(b), d.response(Gtk.ResponseType.OK)), minw=75, h=23, pad=20) for b in buttons]; [b.layout(d.cv, 999) for b in bs]
    bw = max(75, max(b.t.tw for b in bs) + 20); [setattr(b, 'minw', bw) for b in bs]; pad = (w - bw * len(bs) - 6 * (len(bs) - 1)) // 2 - 11        # 11: left margin
    ic = {'info': 'dialog-information', 'warning': 'dialog-warning', 'error': 'dialog-error', 'question': 'dialog-question'}[icon]
    d.fit(V(H((Img(icon=ic), 51), (V(Text(text), pad=(2, 0, 0, 0)), None), minh=32), Gap(17), H(*[x for i, b in enumerate(bs) for x in (((Gap(0), 6),) if i else ()) + ((b, bw),)], pad=(0, 0, 0, pad)), pad=(9, 5, 10, 11)))
    d.show_all(); d.focus(bs[default]); d.run(); d.destroy()
    return out[0] if out else ('Cancel' if 'Cancel' in buttons else 'No' if 'No' in buttons else buttons[-1])


def restart(parent):
    return message(parent, 'Microsoft Internet Explorer', 'You must restart your computer to complete the installation.\nIf you want to restart later, or close other programs first, click Cancel, and then restart your computer manually.\n\n'
                   'Do you want to restart now?', 'question', ('OK', 'Cancel')) == 'OK'


class Box(Gtk.Box):
    """sunken white field around a scrolling page"""
    def __init__(self, block, w, h, bg=WHITE):
        super().__init__(); self.set_size_request(w, h); f = Frame(bg, auto=False); self.cv = f.cv
        for m in ('start', 'end', 'top', 'bottom'):
            getattr(f, 'set_margin_' + m)(2)
        self.pack_start(f, True, True, 0)
        import ieframe
        self.connect('draw', lambda s, cr: (lambda a: (ieframe.edge(cr, 0, 0, a.width, a.height, ieframe.GREY, WHITE), ieframe.edge(cr, 1, 1, a.width - 2, a.height - 2, ieframe.DARK, FACE)))(s.get_allocation()) and False)
        self.cv.set(block)


def boxed(parent, title, w, head, blocks, h, buttons, default=0, bg=WHITE):
    """dialog: text, scrolling field, buttons at the right. Returns the button's text or None."""
    d = Dialog(parent, title, w, 10); d.area.remove(d.cv); out = []
    top = Canvas(FACE); t = V(*head, pad=(10, 10, 6, 10)); top.set(t); top.set_size_request(w, t.layout(top, w)); d.area.pack_start(top, False, False, 0)
    b = Box(V(*blocks, pad=(6, 8, 6, 8)), w - 20, h, bg); b.set_margin_start(10); b.set_margin_end(10); d.area.pack_start(b, True, True, 0)
    bs = [Button(x, lambda x=x: (out.append(x), d.response(1))) for x in buttons]
    bot = Canvas(FACE); bot.set_size_request(w, 41); row = [(Gap(0), None)]
    for x in bs:
        row += [(x, 80), (Gap(0), 4)]
    bot.set(H(*row, pad=(10, 6, 10, 10))); d.area.pack_start(bot, False, False, 0); d.cv = bot
    d.show_all(); d.focus(bs[default]); d.body = b; d.run(); d.destroy()
    return out[0] if out else None


def listing(parent, title, text, pkgs):
    boxed(parent, 'Windows Update' + WEB, 420, [Text(title, bold=True), Gap(6), Text(text)], [Text('%s  %s' % (p['name'], p.get('ver', ''))) for p in pkgs], 180, ('Close',))


def removal(parent, items):
    """names every package that would go; default is No"""
    apps = [a for i in items for a in i.get('apps', ())]
    head = [H((Img(icon='dialog-warning'), 42), (V(Text('To install these updates, Windows Update must remove the following items from your computer:', bold=True), *([Gap(6), Text('Programs that will no longer be available: ' + ', '.join(apps) + '.')] if apps else [])), None))]
    r = boxed(parent, 'Windows Update' + WEB, 420, head, [V(Text(B(plain('%s  %s' % (i['name'], i.get('ver', ''))))), Text(i.get('summary', '') or ' '), pad=(0, 0, 5, 0)) for i in items], 150, ('Remove', 'Cancel'), default=1)
    return r == 'Remove'


def eula(parent, items):
    """'For the following updates' ... Accept / Don't Accept, one agreement after another"""
    for u, text in items:
        d = Dialog(parent, 'Microsoft Windows Update' + WEB, 373, 10); d.area.remove(d.cv); w = 373; ok = []
        def part(*b, pad=(0, 10, 0, 10), h=None):
            c = Canvas(FACE); v = V(*b, pad=pad); c.set(v); c.set_size_request(w, h or v.layout(c, w)); d.area.pack_start(c, False, False, 0)
            return c
        part(Text('For the following updates:'), V(Text(u.title, bold=True), pad=(6, 6, 6, 6), minh=60), Text('Please read the following license agreement. Press the PAGE DOWN key to see the rest of the agreement.'), Gap(3), pad=(10, 10, 0, 10))
        b = Box(V(*[Text(p or ' ') for p in text.split('\n')], pad=(16, 12, 12, 10)), w - 20, 150, FACE); b.set_margin_start(10); b.set_margin_end(10); d.area.pack_start(b, False, False, 0)
        acc = Button('Accept', lambda: (ok.append(1), d.response(1)), pad=14); no = Button("Don't Accept", lambda: d.response(2), pad=14); pr = Button('Print', lambda: print_page(d, b.cv), pad=14); [x.layout(b.cv, 999) for x in (acc, no, pr)]
        bot = part(Gap(13), Text(B('Do you accept the terms of the pending License Agreement?')), Gap(13), Text("If you choose Don't Accept, install will close. To install you must accept this agreement."), Gap(16),
                   H((Gap(0), None), (acc, acc.bw), (Gap(0), 7), (no, no.bw), (Gap(0), 5), (pr, pr.bw), (Gap(0), 3)), pad=(0, 10, 10, 10))
        d.cv = bot; d.show_all(); b.cv.grab_focus(); d.run(); d.destroy()
        if not ok:
            return False
    return True


class Details:
    """'Read more...': description, version, packages and what changed (fetched when opened)"""
    def __init__(self, parent, u, be):
        self.u = u; d = self.d = Dialog(parent, 'Windows Update' + WEB, 480, 10, WHITE); d.area.remove(d.cv); self.more = False; self.logs = []
        self.f = Frame(WHITE, auto=True); self.f.set_size_request(480, 340); d.area.pack_start(self.f, True, True, 0); d.cv = bot = Canvas(WHITE); bot.set_size_request(480, 40)
        c = Button('Close', lambda: d.response(1)); bot.set(H((Gap(0), None), (Button('Print', lambda: print_page(d, self.f.cv)), 80), (Gap(0), 4), (c, 80), pad=(9, 10, 10, 10))); d.area.pack_start(bot, False, False, 0)
        self.wait = 'Getting information about this update...'; self.fill(); be.changes(u, self.got); self.alive = True
        d.show_all(); d.focus(c); d.run(); self.alive = False; d.destroy()

    def got(self, logs, note=''):
        if getattr(self, 'alive', True):
            self.logs, self.wait = logs, note; self.fill()

    def toggle(self):
        self.more = not self.more; self.fill()

    def fill(self):
        u = self.u; b = [Heading(u.title), Gap(12), Text('Download size: ', B(size_text(u.size) if u.size else 'unknown')), Gap(4), Text(u.desc), Gap(12)]
        if u.items:
            n = len(u.items); t = A(('Hide' if self.more else 'Show') + ' the %d component%s in this update' % (n, '' if n == 1 else 's'), self.toggle)
            b += [H((Img('minus' if self.more else 'plus', cb=self.toggle), 17), (Text(t), None))]
            if self.more:
                part = lambda i: plain('%s  %s \u2192 %s' % (i[0], i[2] or 'new', i[3])).partition('  ')
                b += [V(*[V(Text(B(part(i)[0]), ''.join(part(i)[1:])), Text(i[4], colour='#808080'), pad=(0, 0, 3, 0)) for i in u.items], pad=(4, 0, 0, 17))]
            b.append(Gap(12))
        for t, names in (('The following items will be installed automatically when you install this update:', u.needs), ('Installing this update removes:', u.drops)):
            if names:
                b += [Text(t, bold=True), Gap(3), Text(', '.join(names)), Gap(12)]
        b += [Text('What this update changes', bold=True), Gap(4)]
        for name, text in self.logs:
            b += ([Text(name, bold=True, colour=SUBHEAD)] if name else []) + [Text(text), Gap(9)]
        if self.wait or not self.logs:
            b.append(Text(self.wait or 'No further information is available for this update.', colour='#808080'))
        self.f.cv.set(V(*b, pad=(12, 14, 8, 14)), top=not self.logs and not self.more)


def history_item(parent, r):
    when = time.strftime('%A, %B %d, %Y %I:%M %p', time.localtime(r['when'])).replace(' 0', ' ')
    boxed(parent, 'Windows Update' + WEB, 460, [Text(r['title'], bold=True), Gap(6), Text('Status: ', B(r['status'])), Text('Date: ' + when), Text('Source: ' + r['source'])] + ([Gap(4), Text(r['note'])] if r.get('note') else []),
          [Text(x) for x in r['items']] or [Text('No further information.')], 200, ('Close',))


class Progress:
    """The download-and-install window. update(dict) from the backend: phase, item, frac, size, left, inst, cancel."""
    def __init__(self, parent, kind='install', cancel=None):
        self.cancel_cb, self.kind, self.parent = cancel, kind, parent; self.asked = self.over = False
        d = self.d = Dialog(parent, 'Windows Update' + WEB, 366, 10); d.connect('delete-event', lambda *a: self.cancel() or True); d.connect('response', lambda *a: GLib.idle_add(self.keep))
        self.msg = Text(''); self.status = Text(''); self.size = Text('', align='right', nowrap=True); self.tl = Text('Download time remaining:'); self.left = Text('', align='right', nowrap=True)
        self.b1, self.b2 = Bar(), Bar(); self.btn = Button('Cancel', self.cancel, align='center')
        self.first = {'install': 'Windows Update is downloading the updates to be installed on your computer. Please wait.', 'repair': 'Windows is finishing the interrupted installation. Please wait.'}[kind]
        det = [V(H((self.status, None, 'm'), minh=36))]
        if kind == 'install':
            det += [H((Text('Download progress:'), .6), (self.size, .4), pad=(0, 4, 0, 1)), Gap(3), self.b1, Gap(4), H((self.tl, .6), (self.left, .4), pad=(0, 4, 12, 1))]
        det += [H((Text('Install progress:'), None), pad=(0, 4, 0, 1)), Gap(3), self.b2, Gap(4)]
        self.root = V(H((V(Img(icon='system-software-install', size=32), pad=(6, 0, 0, 0)), 42), (self.msg, None), minh=40), V(*det, pad=(0, 6, 6, 6)), Gap(4), self.btn, pad=(9, 11, 9, 11))
        self.update({'phase': 'start', 'item': 'Preparing to download...' if kind == 'install' else 'Checking the installed components...', 'cancel': kind == 'install'})
        d.show_all(); d.focus(self.btn); self.timer = GLib.timeout_add(120, self.tick)

    def keep(self):
        if not self.over:
            self.d.show()
        return False

    def tick(self):
        for b in (self.b1, self.b2):
            if b.value is None:
                b.phase += 1; self.d.cv.queue_draw()
        return True

    def update(self, p):
        ph = p.get('phase')
        self.msg.runs = ({'install': 'Windows Update is installing the updates on your computer. Please wait.', 'wait': 'Another program is installing or removing software. Windows Update continues when it is finished.'}.get(ph, self.first) if self.kind == 'install' else self.first,)
        if 'item' in p: self.status.runs = (p['item'],)
        if 'size' in p: self.size.runs = (p['size'],)
        if 'frac' in p: self.b1.value = p['frac']
        if 'inst' in p: self.b2.value = p['inst']
        if 'left' in p: self.left.runs = (p['left'],)
        if 'cancel' in p: self.btn.enabled = bool(p['cancel']) and not self.asked
        self.d.cv.set(self.root, top=False) if self.d.cv.root is None else self.d.cv.relayout()
        self.d.cv.set_size_request(366, self.root.layout(self.d.cv, 366))

    def cancel(self):
        if not self.btn.enabled or self.cancel_cb is None:
            return
        if message(self.d, 'Microsoft Internet Explorer', 'Are you sure you want to cancel the installation?\n\nUpdates that are already installed stay installed.', 'question', ('Yes', 'No'), 1) == 'Yes' and not self.over:
            self.asked = True; self.btn.enabled = False; self.status.runs = ('Canceling...',); self.d.cv.relayout(); self.cancel_cb()

    def finish(self):
        self.over = True; GLib.source_remove(self.timer); self.d.destroy()


def print_page(parent, cv):
    """File > Print: the page as it is laid out, on the printer's paper"""
    op = Gtk.PrintOperation(); op.set_job_name('Windows Update'); w = 640
    def begin(o, ctx):
        k = ctx.get_width() / w; op.h = ctx.get_height() / k; total = cv.root.layout(cv, w); o.set_n_pages(max(1, int(-(-total // op.h))))
    def page(o, ctx, n):
        cr = ctx.get_cairo_context(); k = ctx.get_width() / w; cr.scale(k, k); cr.rectangle(0, 0, w, op.h); cr.clip(); cv.root.draw(cv, cr, 0, -n * op.h)
    op.connect('begin-print', begin); op.connect('draw-page', page); op.connect('end-print', lambda *a: cv.relayout())
    try:
        op.run(Gtk.PrintOperationAction.PRINT_DIALOG, parent if isinstance(parent, Gtk.Window) else None)
    except GLib.Error as e:
        message(parent, 'Windows Update', 'The page could not be printed.\n\n' + e.message, 'error')
    cv.relayout()
