"""Active Desktop's windows: the Web page of Display Properties (shell32 29953), New Active Desktop Item (29954), an item's properties
(webcheck 6026 and 6017). What they set is ~/.config/paneless/activedesktop.json; paneless-webdesk draws it (see paneless_webdesk.py)."""
import json
import os
import sqlite3
import sys
import time

from cplbase import Gtk, Gdk, GLib, GdkPixbuf, Pango, Sheet, DRY, message, scale_factor
import w2kdlg
from w2kdlg import DlgPage, add_page, S
import paneless_webdesk as wd
import cairo

W = 'webcheck'
CPL = lambda d: json.loads(json.dumps(d))                       # noqa: E731 - a copy
_pics = {}


def ask(parent, text, title=None):
    d = Gtk.MessageDialog(transient_for=parent, modal=True, message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.YES_NO, text=text)
    d.set_title(title or (parent.get_title() if parent else 'Active Desktop'))
    r = d.run()
    d.destroy()
    return r == Gtk.ResponseType.YES


# ----------------------------------------------------------------------------- the small picture of the desktop
def thumbnail(cr, ident, url, x, y, w, h):
    """what the item looks like on the desktop now; white as long as nobody has seen it"""
    s = wd.state().get(ident, {})
    path = s.get('file') if s.get('url') == url else wd.local(url) if wd.is_picture(url) else None
    sf = scale_factor()
    key = (path, w, h)
    if path and key not in _pics:
        try:
            pb = GdkPixbuf.Pixbuf.new_from_file(path).scale_simple(max(1, w * sf), max(1, h * sf), GdkPixbuf.InterpType.BILINEAR)
            _pics[key] = Gdk.cairo_surface_create_from_pixbuf(pb, sf, None)
        except (GLib.Error, TypeError):
            _pics[key] = None
    cr.save()
    cr.rectangle(x, y, w, h); cr.clip()
    cr.set_source_rgb(1, 1, 1); cr.paint()
    if path and _pics[key]:
        cr.set_source_surface(_pics[key], x, y); cr.paint()
    cr.restore()


class WebPage:
    """The Web page. sheet: Display Properties, whose Apply calls save()"""

    def __init__(self, sheet, monitor):
        self.sheet, self.d = sheet, wd.load()
        self.old = CPL(self.d)
        p = self.p = DlgPage('shell32', '29953', custom={30069: lambda c: monitor(self.draw)})
        add_page(sheet, p)
        tv = self.tv = p.w[30064]
        self.store = Gtk.ListStore(bool, str, str)               # shown, name, id
        tv.set_model(self.store)
        for col in tv.get_columns():
            tv.remove_column(col)
        tr = Gtk.CellRendererToggle()
        tr.connect('toggled', self.toggled)
        col = Gtk.TreeViewColumn(); col.pack_start(tr, False); col.add_attribute(tr, 'active', 0)
        tx = Gtk.CellRendererText(ellipsize=Pango.EllipsizeMode.END); col.pack_start(tx, True); col.add_attribute(tx, 'text', 1)
        tv.append_column(col)
        tv.set_search_column(1)
        self.fill()
        p.check(30071, self.d['on'])
        p.w[30071].connect('toggled', lambda *_: self.look(True))
        tv.get_selection().connect('changed', lambda *_: self.look())
        tv.connect('key-press-event', self.key)
        tv.connect('row-activated', lambda *_: self.properties())
        p.click(30065, self.new)
        p.click(30066, self.delete)
        p.click(30067, self.properties)
        self.look()

    def on(self):
        return self.p.check(30071)

    def switch(self, on):
        self.p.check(30071, on)

    def fill(self, chosen=None):
        self.store.clear()
        for i in self.d['items']:
            it = self.store.append([bool(i.get('shown')), i.get('name') or i.get('url', ''), i['id']])
            if i['id'] == chosen:
                self.tv.get_selection().select_iter(it)

    def chosen(self):
        m, it = self.tv.get_selection().get_selected()
        return wd.item(self.d, m[it][2]) if it else None

    def look(self, edited=False):
        on, i = self.on(), self.chosen()
        if edited and on and i is None and len(self.store):
            self.tv.get_selection().select_path(Gtk.TreePath.new_first())
            i = self.chosen()
        self.p.sensitive(30064, on)
        self.tv.set_can_focus(on)
        ctx = self.tv.get_style_context()
        (ctx.remove_class if on else ctx.add_class)('paneless-cpl2-disabled-list')     # a list that is off has the colour of the dialog
        self.p.sensitive(30065, on)
        self.p.sensitive(30066, on and i is not None and i['id'] != wd.HOMEPAGE)
        self.p.sensitive(30067, on and i is not None)
        self.p.w[30069].queue_draw()
        if edited:
            self.sheet.changed()

    def toggled(self, _r, path):
        row = self.store[path]
        row[0] = not row[0]
        wd.item(self.d, row[2])['shown'] = row[0]
        self.tv.get_selection().select_path(Gtk.TreePath.new_from_string(str(path)))
        self.look(True)

    def key(self, _w, ev):
        if ev.keyval == Gdk.KEY_space:
            m, it = self.tv.get_selection().get_selected()
            if it:
                self.toggled(None, m.get_path(it).to_string())
            return True
        if ev.keyval == Gdk.KEY_Delete:
            i = self.chosen()
            if i and i['id'] != wd.HOMEPAGE:
                self.delete()
            return True
        return False

    def new(self):
        i = new_dialog(self.sheet, self.d)
        if i:
            self.fill(i['id'])
            self.look(True)

    def delete(self):
        i = self.chosen()
        if i and ask(self.sheet, S('shell32', 30253)):
            self.d['items'].remove(i)
            self.fill()
            self.look(True)

    def properties(self):
        i = self.chosen()
        if i:
            Properties(self.d, i, self.sheet, lambda: self.look(True))

    def draw(self, cr, x, y, w, h):
        if not self.on():
            return
        g, a = geometry()
        i0 = self.chosen()
        for i in self.d['items']:
            if not i.get('shown'):
                continue
            ix, iy, iw, ih = wd.rect(self.d, i, g[0], g[1], a)
            kx, ky = w / g[0], h / g[1]
            r = x + int(ix * kx), y + int(iy * ky), max(3, int(iw * kx)), max(3, int(ih * ky))
            thumbnail(cr, i['id'], wd.address(i), *r)
            cr.set_source_rgb(*((.04, .14, .42) if i is i0 else (.5, .5, .5)))
            cr.set_line_width(1)
            cr.rectangle(r[0] + .5, r[1] + .5, r[2] - 1, r[3] - 1); cr.stroke()

    def save(self, wallpaper):
        """Apply. Places and sizes may have been changed with the mouse meanwhile: those of the file count"""
        self.d['on'], self.d['wallpaper'] = self.on(), wallpaper
        if self.d == self.old:
            return
        now = wd.load()
        for i in self.d['items']:
            j = wd.item(now, i['id'])
            for k in ('rect', 'full', 'split'):
                i.pop(k, None)
                if j and k in j:
                    i[k] = j[k]
        self.d['lock'] = now['lock']
        self.old = CPL(self.d)
        if not DRY:
            wd.save(self.d)
            wd.update()


def geometry():
    d = Gdk.Display.get_default()
    m = d.get_primary_monitor() or d.get_monitor(0)
    g, a = m.get_geometry(), m.get_workarea()
    return (g.width, g.height), a.y + a.height - g.y


# ----------------------------------------------------------------------------- New Active Desktop Item
def picture(c):
    pb = GdkPixbuf.Pixbuf.new_from_file('/usr/share/paneless/cpl2/bmp/webdesk-310.png')
    da = Gtk.DrawingArea()

    def draw(_w, cr):
        Gdk.cairo_set_source_pixbuf(cr, pb, 0, 0)
        cr.get_source().set_filter(cairo.Filter.NEAREST)
        cr.paint()
        return True
    da.connect('draw', draw)
    return da


def new_dialog(parent, d):
    """-> the new item, already in d, or None"""
    dlg = w2kdlg.dialog(parent, 'shell32', '29954')
    p = dlg.page
    pic = next(c for c in p.ctrls if c.text == '#310')
    x, y, w, h = pic.px()
    da = picture(pic)
    da.set_size_request(w, h)
    p.put(da, max(0, x), max(0, y))
    p.sensitive(30076, False)                                    # the gallery is gone: Microsoft closed it
    e = p.w[30074]
    e.set_activates_default(True)
    p.sensitive(1, False)
    e.connect('changed', lambda *_: p.sensitive(1, bool(e.get_text().strip())))

    def browse():
        fc = Gtk.FileChooserDialog(title='Browse', transient_for=dlg, action=Gtk.FileChooserAction.OPEN)
        fc.add_buttons('Cancel', Gtk.ResponseType.CANCEL, '_Open', Gtk.ResponseType.ACCEPT)
        for name, pats in ((S('shell32', 30263, 'Active Desktop Files'), wd.PAGES + wd.PICTURES), ('HTML Document', wd.PAGES), ('Picture', wd.PICTURES)):
            f = Gtk.FileFilter(); f.set_name(name)
            for q in pats:
                f.add_pattern('*' + q); f.add_pattern('*' + q.upper())
            fc.add_filter(f)
        if fc.run() == Gtk.ResponseType.ACCEPT:
            e.set_text(shown(fc.get_filename()))
        fc.destroy()
    p.click(30075, browse)
    dlg.show_all()
    e.grab_focus()
    item = None
    while dlg.run() == Gtk.ResponseType.OK:
        url = wd.typed(e.get_text())
        if not url or wd.local(url) and not wd.local(url).lower().endswith(wd.PAGES + wd.PICTURES):
            message(dlg, S('shell32', 30250), Gtk.MessageType.ERROR)
        elif any(wd.address(i).rstrip('/') == url.rstrip('/') for i in d['items'] if i['id'] != wd.HOMEPAGE):
            message(dlg, S('shell32', 30248), Gtk.MessageType.WARNING)
        else:
            f = wd.local(url)
            item = wd.add(d, url, os.path.splitext(os.path.basename(f))[0] if f else '')
            if f or added(dlg, d, item):
                break
            d['items'].remove(item)
            item = None
            break
        e.grab_focus()
    dlg.destroy()
    return item


def added(parent, d, item):
    """webcheck 6002: the question before a page of the Internet comes to the desktop"""
    q = w2kdlg.dialog(parent, W, '6002', custom={2112: lambda c: value(item['name']), 2113: lambda c: value(item['url'])})
    icon = next(c for c in q.page.ctrls if c.text == '#160')
    x, y = icon.px()[:2]
    im = Gtk.Image.new_from_icon_name('text-html', Gtk.IconSize.DIALOG)
    im.set_pixel_size(32)
    q.page.put(im, x, y)
    q.page.click(2114, lambda: Properties(d, item, q, lambda: None, page=1))
    q.show_all()
    r = q.run()
    q.destroy()
    return r == Gtk.ResponseType.OK


def value(text):
    la = Gtk.Label(label=text, xalign=0.0, ellipsize=Pango.EllipsizeMode.MIDDLE)
    return la


def shown(path):
    """/home/user/x -> C:\\home\\user\\x, as everywhere"""
    try:
        sys.path.append('/usr/lib/paneless-explorer')
        import shellns
        return shellns.to_win(path)
    except Exception:                                            # noqa: BLE001
        return path


def new_item(*_):
    """the desktop's menu: New Desktop Item..."""
    d = wd.load()
    if new_dialog(None, d):
        d['on'] = True
        wd.save(d)
        wd.update()


# ----------------------------------------------------------------------------- an item's properties
def visits(url):
    """how often Internet Explorer has been there"""
    try:
        sys.path.append('/usr/lib/paneless/inetcpl')
        import store
        db = sqlite3.connect('file:%s?mode=ro&immutable=1' % (store.profile_dir() + '/places.sqlite').replace('?', '%3f'), uri=True)
        with db:
            r = db.execute('select visit_count from moz_places where url in (?, ?)', (url, url.rstrip('/') + '/')).fetchone()
        db.close()
        return r[0] if r else 0
    except Exception:                                            # noqa: BLE001 - no profile yet
        return 0


def size(n):
    return '%.1f MB' % (n / 1048576) if n >= 1048576 else '%d KB' % ((n + 1023) // 1024)


def moment(t):
    try:
        import paneless_region as region
        return region.stamp(t)
    except Exception:                                            # noqa: BLE001
        return time.strftime('%x %X', time.localtime(t))


RESULT = {'ok': (8024, 'Successful'), 'timeout': (8154, 'Updated'), 'connect': (8053, 'Unable to connect to the Internet'), 'error': (8023, 'Failed')}


class Properties(Sheet):
    """d, i: changed only with OK. done: called after that"""

    def __init__(self, d, i, parent=None, done=None, page=0):
        super().__init__((i.get('name') or i.get('url')) + ' Properties', 'text-html', width=w2kdlg.mx(227) + 16, apply_cb=self.save, parent=parent)
        self.d, self.i, self.done = d, i, done
        url, s = wd.address(i), wd.state().get(i['id'], {})
        p = self.web = DlgPage(W, '6026')
        add_page(self, p, 'Web Document')
        p.w[2161].set_from_icon_name('text-html', Gtk.IconSize.DIALOG)
        p.w[2161].set_pixel_size(32)
        p.w[2161].set_halign(Gtk.Align.START); p.w[2161].set_valign(Gtk.Align.START)
        p.text(2091, i.get('name') or url)
        p.text(2121, shown(wd.local(url)) if wd.local(url) else url)
        p.text(2164, str(visits(url)))
        p.check(2165, True)
        p.sensitive(2165, False)                                 # what is on the desktop is always kept
        p.text(2168, moment(s['synced']) if s.get('synced') else S(W, 8113, 'None'))
        p.text(2170, size(s['bytes'] + (os.path.getsize(s['file']) if os.path.exists(s.get('file', '')) else 0)) if s.get('bytes') is not None else size(0))
        p.text(2172, S(W, *RESULT[s['result']]) if s.get('result') in RESULT else '')
        p.hide(2183)
        q = self.sched = DlgPage(W, '6017')
        add_page(self, q, 'Schedule')
        tv = self.tv = q.w[2105]
        self.store = Gtk.ListStore(bool, str, object)
        tv.set_model(self.store)
        for col in tv.get_columns():
            tv.remove_column(col)
        tv.set_headers_visible(False)
        tr = Gtk.CellRendererToggle()
        tr.connect('toggled', self.toggled)
        col = Gtk.TreeViewColumn(); col.pack_start(tr, False); col.add_attribute(tr, 'active', 0)
        tx = Gtk.CellRendererText(); col.pack_start(tx, True); col.add_attribute(tx, 'text', 1)
        tv.append_column(col)
        on = i.get('schedules') or []
        for sc in d['schedules']:
            self.store.append([sc['name'] in on, self.words(sc), dict(sc)])
        q.check(2100 if i.get('auto') else 2089, True)
        q.w[2100].connect('toggled', lambda *_: (self.look(), self.changed()))
        tv.get_selection().connect('changed', lambda *_: self.look())
        tv.connect('key-press-event', self.key)
        tv.connect('row-activated', lambda *_: self.edit())
        q.click(2107, lambda: self.edit(True))
        q.click(2108, self.drop)
        q.click(2104, self.edit)
        self.look()
        self.show_all()
        self.notebook.set_current_page(page)

    @staticmethod
    def words(s):
        t = clock(s['at'])
        return s['name'] + ': ' + (S(W, 8236, 'Daily at %2!.1023ws!') if s['days'] == 1 else S(W, 8232)).replace('%1!.1023ws!', str(s['days'])).replace('%2!.1023ws!', t)

    def look(self):
        on = self.sched.check(2100)
        one = self.tv.get_selection().get_selected()[1] is not None
        self.sched.sensitive(2105, on)
        self.sched.sensitive(2107, on)
        self.sched.sensitive(2108, on and one)
        self.sched.sensitive(2104, on and one)

    def toggled(self, _r, path):
        self.store[path][0] = not self.store[path][0]
        self.changed()

    def key(self, _w, ev):
        m, it = self.tv.get_selection().get_selected()
        if it and ev.keyval == Gdk.KEY_space:
            self.toggled(None, m.get_path(it))
            return True
        if it and ev.keyval == Gdk.KEY_Delete:
            self.drop()
            return True
        return False

    def drop(self):
        m, it = self.tv.get_selection().get_selected()
        if it and ask(self, S(W, 8230).replace('%1!.1023ws!', m[it][2]['name']), S(W, 8239, 'Confirm Schedule Delete')):
            m.remove(it)
            self.changed()

    def edit(self, new=False):
        m, it = self.tv.get_selection().get_selected()
        old = None if new or not it else m[it][2]
        from faxwiz import TimeField
        x = w2kdlg.dialog(self, W, '6025', title=None if new else 'Edit Schedule', custom={2109: TimeField})
        p, field = x.page, x.page.w[2109]
        p.updown(2103, 2102, 1, 99)
        p.text(2102, str(old['days'] if old else 1))
        field.set(old['at'][0] * 60 + old['at'][1] if old else time.localtime().tm_hour * 60 + time.localtime().tm_min)
        p.text(2106, old['name'] if old else 'My Custom Schedule')
        p.w[2106].set_activates_default(True)
        p.sensitive(2188, False)                                 # a connection is never dialed for this
        x.show_all()
        while x.run() == Gtk.ResponseType.OK:
            name, t = p.text(2106).strip()[:60], field.get()
            try:
                days = min(99, max(1, int(p.text(2102))))
            except ValueError:
                days = 1
            twin = next((r for r in m if r[2]['name'].lower() == name.lower() and r[2] is not old), None)
            if not name:
                message(x, S(W, 8246), Gtk.MessageType.WARNING)
                continue
            if twin:
                message(x, S(W, 8233).replace('%.1023ws', name).split(' with the')[0] + '.', Gtk.MessageType.WARNING)
                continue
            s = {'name': name, 'days': days, 'at': [t // 60, t % 60]}
            if old:
                m[it][1], m[it][2] = self.words(s), s
            else:
                self.tv.get_selection().select_iter(m.append([True, self.words(s), s]))
            self.changed()
            break
        x.destroy()

    def save(self):
        d, i = self.d, self.i
        gone = {s['name'] for s in d['schedules']} - {r[2]['name'] for r in self.store}
        d['schedules'] = [r[2] for r in self.store]
        i['schedules'] = [r[2]['name'] for r in self.store if r[0]]
        i['auto'] = self.sched.check(2100) and bool(i['schedules'])
        for j in d['items']:
            if j is not i and j.get('schedules'):
                j['schedules'] = [n for n in j['schedules'] if n not in gone]
        if self.done:
            self.done()


def clock(at):
    from faxwiz import TimeField
    return TimeField.words(at[0] * 60 + at[1])


def show(ident='', *_):
    """the bar of an item on the desktop: Properties"""
    d = wd.load()
    i = wd.item(d, ident)
    if i is None:
        return None

    def done():
        now = wd.load()
        j = wd.item(now, ident)
        if j is not None:
            j.update({k: i[k] for k in ('schedules', 'auto')})
            now['schedules'] = d['schedules']
            wd.save(now)
            wd.update()
    return Properties(d, i, None, done)
