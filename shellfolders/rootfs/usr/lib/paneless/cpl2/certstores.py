"""'Certificates' (cryptui.dll 229) and its 'Advanced Options' (230): Users and Passwords > Advanced > Certificates.

Personal is the user's own store (admintools' owncerts.py) and Trusted Root the authorities this computer trusts, as in certmgr.msc.
There is no store of other people's or of intermediate certificates here: these two lists are empty, as on a new Windows 2000.
Whom the computer trusts is not changed from this window, so Import and Remove work for Personal only.
"""
import json
import os
import re
import sys

from cplbase import Gtk, Gdk, GLib, message
import certview as cv
import w2kdlg
from w2kdlg import DlgPage, S, mx, my

sys.path.append('/usr/local/lib/paneless/admintools')              # last: only for what is not here
CONF = os.path.expanduser('~/.config/paneless/certificates.json')
DRAG = os.path.join(GLib.get_user_cache_dir(), 'paneless', 'certificates')
T = cv.T
STORES = (6359, 6360, 6361, 6362)
CLIENT, MAIL, ANY = '1.3.6.1.5.5.7.3.2', '1.3.6.1.5.5.7.3.4', '2.5.29.37.0'
CHOICE = [o for o in cv.EKU if o not in (CLIENT, MAIL, ANY)]     # what "<Advanced Purposes>" can mean


def usages(c):
    """The purposes a certificate names itself; one that names none is good for all"""
    try:
        return [o.dotted_string for o in c.extensions.get_extension_for_class(cv.x509.ExtendedKeyUsage).value]
    except cv.x509.ExtensionNotFound:
        return [ANY]
    except ValueError:
        return []


def settings():
    got = {}
    try:
        with open(CONF) as f:
            got = json.load(f)
    except (OSError, ValueError):
        pass
    got = got if isinstance(got, dict) else {}
    want = got.get('purposes')
    return {'purposes': [o for o in want if o in CHOICE] if isinstance(want, list) else list(CHOICE),
            'format': got.get('format') if got.get('format') in ('der', 'pem', 'p7b') else 'der', 'chain': got.get('chain') is True}


def table(tv, titles):
    for c in tv.get_columns():
        tv.remove_column(c)
    tv.set_headers_visible(True)
    for i, (title, w) in enumerate(titles):
        r = Gtk.CellRendererText(ellipsize=cv.Pango.EllipsizeMode.END)
        c = Gtk.TreeViewColumn(title)
        if i == 0:
            p = Gtk.CellRendererPixbuf(icon_name='application-certificate')
            c.pack_start(p, False)
        c.pack_start(r, True)
        c.add_attribute(r, 'text', i)
        c.set_sizing(Gtk.TreeViewColumnSizing.FIXED); c.set_fixed_width(w); c.set_resizable(True)
        c.set_clickable(True)                                   # sorts without an arrow, as in Windows
        c.connect('clicked', lambda _c, n=(0, 1, 4, 3)[i]: tv.get_model().set_sort_column_id(n, int(
            tv.get_model().get_sort_column_id() == (n, Gtk.SortType.ASCENDING))))
        tv.append_column(c)


class Certificates(Gtk.Dialog):
    def __init__(self, parent=None):
        super().__init__(title=T(6363), transient_for=parent, modal=parent is not None)
        self.set_resizable(False)
        p = self.p = DlgPage('cryptui', '229', custom={1113: lambda c: self.tabs()})
        self.get_content_area().set_border_width(0)
        self.get_content_area().pack_start(p, False, False, 0)
        bar = self.get_action_area()
        self.connect('show', lambda w: bar.hide())
        self.connect('realize', lambda w: w.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE))
        self.st = settings()
        self.tv = p.w[1111]
        sw = p.outer[1111]                                      # above the tab control, which comes after it in the template
        x, y = sw._w2k_rect[:2]
        Gtk.Fixed.remove(p, sw); p.put(sw, x, y)
        self.store = Gtk.ListStore(str, str, str, str, float, object)
        self.tv.set_model(self.store)
        table(self.tv, ((T(6220), 130), (T(6221), 130), (T(6223), 80), (T(6368), 95)))
        self.store.set_sort_column_id(0, Gtk.SortType.ASCENDING)
        self.tv.get_selection().set_mode(Gtk.SelectionMode.MULTIPLE)
        self.tv.get_selection().connect('changed', lambda *_: self.picked())
        self.tv.connect('row-activated', lambda *_: self.view())
        self.tv.enable_model_drag_source(Gdk.ModifierType.BUTTON1_MASK, [], Gdk.DragAction.COPY)
        self.tv.drag_source_add_uri_targets()
        self.tv.connect('drag-data-get', self.drag)
        p.combo(1112, [('all', T(6364)), (CLIENT, cv.EKU[CLIENT]), (MAIL, cv.EKU[MAIL]), ('more', T(6358))], 'all')
        p.w[1112].connect('changed', lambda *_: self.fill())
        p.click(1114, self.import_)
        p.click(1115, self.export)
        p.click(1117, self.remove_)
        p.click(1118, self.advanced)
        p.click(1116, self.view)
        p.click(1, self.destroy)
        p.w[1].set_can_default(True)
        self.connect('key-press-event', lambda w, e: e.keyval == Gdk.KEY_Escape and (w.destroy() or True))
        self.all = {}
        self.show_all()
        p.w[1].grab_default()
        self.nb.connect('switch-page', lambda _n, _p, i: self.fill(i))
        self.fill()
        self.tv.grab_focus()

    def tabs(self):
        """The tab control lies behind the list: its pages are empty"""
        self.nb = Gtk.Notebook()
        self.nb.set_scrollable(True)
        css = Gtk.CssProvider()                                 # both arrows at the right end
        css.load_from_data(b'notebook { -GtkNotebook-has-backward-stepper: false; -GtkNotebook-has-secondary-backward-stepper: true; }')
        self.nb.get_style_context().add_provider(css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        for n in STORES:
            self.nb.append_page(Gtk.Box(), Gtk.Label(label=T(n)))
        return self.nb

    # ------------------------------------------------------------------ the list
    def load(self, i):
        if i not in self.all:
            if i == 0:
                import owncerts
                try:
                    self.all[i] = owncerts.certs()
                except owncerts.Refused as e:
                    message(self, str(e), Gtk.MessageType.ERROR, T(6363))
                    self.all[i] = []
            else:
                self.all[i] = cv.store() if i == 3 else []
        return self.all[i]

    def fill(self, i=None):
        self.i = self.nb.get_current_page() if i is None else i
        want = self.p.w[1112].get_active_id()
        want = None if want == 'all' else set(self.st['purposes']) if want == 'more' else {want}
        self.store.clear()
        for c in self.load(self.i):
            has = usages(c)
            if want is not None and ANY not in has and not want & set(has):
                continue
            try:
                self.store.append([cv.short(c.subject), cv.short(c.issuer), cv.day(c.not_valid_after_utc), '<None>', c.not_valid_after_utc.timestamp(), c])
            except ValueError:                              # a date that cannot be read
                continue
        self.picked()

    def chosen(self):
        m, paths = self.tv.get_selection().get_selected_rows()
        return [m[p][5] for p in paths]

    def picked(self):
        got = self.chosen()
        p = self.p
        p.sensitive(1114, self.i == 0)
        p.sensitive(1115, bool(got))
        p.sensitive(1117, bool(got) and self.i == 0)
        p.sensitive(1116, len(got) == 1)
        names = [T(6364) if ANY in usages(c) else ', '.join(cv.EKU.get(o, o) for o in usages(c)) or '<None>' for c in got[:1]]
        p.w[1121].set_text(names[0] if len(got) == 1 else '')

    def reload(self):
        self.all.clear()
        self.fill()

    # ------------------------------------------------------------------ the buttons
    def view(self):
        got = self.chosen()
        if len(got) == 1:
            cv.Certificate(got[0], parent=self)

    def import_(self):
        import certwiz
        certwiz.import_wizard(self, self.reload)

    def export(self):
        got = self.chosen()
        if len(got) == 1 and self.i == 0:
            import certwiz
            return certwiz.export_wizard(self, got[0])
        many = len(got) > 1                                 # several certificates go into one PKCS #7 file, as in Windows
        kinds = (('p7b', 6367),) if many else (('der', 6365), ('pem', 6366), ('p7b', 6367))
        d = Gtk.FileChooserDialog(title='Save As', transient_for=self, action=Gtk.FileChooserAction.SAVE)
        d.add_buttons('Cancel', Gtk.ResponseType.CANCEL, '_Save', Gtk.ResponseType.OK)
        d.set_do_overwrite_confirmation(True)
        for kind, text in kinds:
            f = Gtk.FileFilter()
            f.set_name(T(text)); f.add_pattern('*' + T(text)[-5:-1]); f.kind = kind
            d.add_filter(f)
        d.set_current_name(filename(got[0], many, kinds[0][0]))
        path = d.get_filename() if d.run() == Gtk.ResponseType.OK else None
        kind = d.get_filter().kind if d.get_filter() else kinds[0][0]
        d.destroy()
        if path:
            path = path if os.path.splitext(path)[1] else path + ('.p7b' if kind == 'p7b' else '.cer')
            try:
                with open(path, 'wb') as f:
                    f.write(encode(got, kind, False))
            except OSError as e:
                message(self, 'The file could not be written.\n%s' % (e.strerror or e), Gtk.MessageType.ERROR, T(6363))

    def remove_(self):
        import owncerts
        d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.WARNING, text=T(6369))
        d.set_title(T(6363))
        d.add_button('_No', Gtk.ResponseType.NO); d.add_button('_Yes', Gtk.ResponseType.YES)
        d.set_default_response(Gtk.ResponseType.YES)
        r = d.run(); d.destroy()
        if r != Gtk.ResponseType.YES:
            return
        try:
            for c in self.chosen():
                owncerts.delete(c)
        except owncerts.Refused as e:
            message(self, str(e), Gtk.MessageType.ERROR, T(6363))
        self.reload()

    def drag(self, _w, _ctx, data, _info, _t):
        """Dragged to a folder: a file in the format of Advanced Options"""
        got = self.chosen()
        if not got:
            return
        kind = 'p7b' if len(got) > 1 else self.st['format']
        os.makedirs(DRAG, 0o700, exist_ok=True)
        path = os.path.join(DRAG, filename(got[0], len(got) > 1, kind))
        with open(path, 'wb') as f:
            f.write(encode(got, kind, self.st['chain']))
        data.set_uris([GLib.filename_to_uri(path)])

    # ------------------------------------------------------------------ Advanced Options (230)
    def advanced(self):
        d = w2kdlg.dialog(self, 'cryptui', '230')
        p = d.page
        store = Gtk.ListStore(bool, str, str)
        for o in CHOICE:
            store.append([o in self.st['purposes'], cv.EKU[o], o])
        tv = p.w[1124]
        for c in tv.get_columns():
            tv.remove_column(c)
        tv.set_model(store)
        tick = Gtk.CellRendererToggle()
        tick.connect('toggled', lambda _r, path: store[path].__setitem__(0, not store[path][0]))
        c = Gtk.TreeViewColumn()
        c.pack_start(tick, False); c.add_attribute(tick, 'active', 0)
        r = Gtk.CellRendererText(); c.pack_start(r, True); c.add_attribute(r, 'text', 1)
        tv.append_column(c); tv.set_headers_visible(False)
        p.combo(1125, [('der', T(6365).split(' (')[0]), ('pem', T(6366).split(' (')[0]), ('p7b', T(6367).split(' (')[0])], self.st['format'])
        p.check(1126, self.st['chain'])
        look = lambda *_: p.sensitive(1126, p.w[1125].get_active_id() == 'p7b')      # only this format holds more than one
        p.w[1125].connect('changed', look)
        look()
        d.show_all()
        if d.run() == Gtk.ResponseType.OK:
            self.st = {'purposes': [r[2] for r in store if r[0]], 'format': p.w[1125].get_active_id(), 'chain': p.check(1126)}
            os.makedirs(os.path.dirname(CONF), exist_ok=True)
            with open(CONF + '.new', 'w') as f:
                json.dump(self.st, f)
            os.replace(CONF + '.new', CONF)
            self.fill()
        d.destroy()


def filename(cert, many, kind):
    name = 'Certificates' if many else re.sub(r'[/\\:*?"<>|\x00-\x1f]', '-', cv.short(cert.subject)).strip(' .')[:80] or 'Certificate'
    return name + ('.p7b' if kind == 'p7b' else '.cer')


def encode(certs, kind, whole):
    enc = cv.serialization.Encoding
    if kind != 'p7b':
        return certs[0].public_bytes(enc.PEM if kind == 'pem' else enc.DER)
    out = list(certs)
    if whole:
        roots = cv.store()
        for c in certs:
            out += [x for x in cv.chain(c, [], roots) if x not in out]
    return cv.pkcs7.serialize_certificates(out, enc.DER)

