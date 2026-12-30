"""Add/Remove Programs (appwiz.cpl), laid out after the original Win2K HTA (default.hta / places.htc /
arp.css): grey places bar (Change or Remove Programs, Add New Programs, Add/Remove Windows
Components, Set Program Access and Defaults: progdefaults.py), expanding program list with Size / Used / Last Used On, Sort by, Close.
Backend: the program list comes from the Add/Remove Programs providers in /usr/lib/paneless/arp.d/
(pkginstall/: deb, flatpak, snap, appimage; wine/: Windows programs), each printing one JSON object per
line {id, name, publisher, version, size_bytes, icon, install_date, uninstall, change[, last_used,
confirm]}; without providers it falls back to dpkg-query. Change/Remove run the provider's argv
(pkginstall's paneless-pkgsetup shows the Windows Installer progress). The Windows Components Wizard
installs/removes a curated optional-package list (components.json) through PackageKit."""
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import time

import packages
import paneless_policy
import paneless_region as region
from cplbase import (Gtk, Gdk, GLib, Pango, SHARE, DRY, log, run, read, message, image, win_icon, dry_spawn,
                     fill, edge, rgb, FACE, SHADOW, DKSHADOW, HILIGHT, SELBG, SELTEXT, WINDOW, WINTEXT, cpl)
import w2kdlg
from w2kdlg import S
import paneless_a11y as a11y  # noqa: E402

NAVY = SELBG
SETUP_PATTERNS = ('*.deb', '*.AppImage', '*.appimage', '*.flatpakref', '*.flatpak', '*.snap', '*.run',
                  '*.exe', '*.msi', '*.bat', '*.cmd', '*.com')


# ----------------------------------------------------------------------------- data
def human(kb):
    if not kb:
        return ''               # not known: nothing is shown
    mb = kb / 1024.0
    if mb >= 1024:
        return '%.2fGB' % (mb / 1024)
    if mb >= 100:
        return '%dMB' % mb
    if mb >= 10:
        return '%.1fMB' % mb
    if mb >= 1:
        return '%.2fMB' % mb
    return '%dKB' % max(1, kb)


def used_label(last):
    """Win2K's 'Used' column: rarely / occasionally / frequently (from the last-run time)."""
    if not last:
        return 'rarely'
    days = (time.time() - last) / 86400
    return 'frequently' if days < 3 else 'occasionally' if days < 30 else 'rarely'


def desktop_entries():
    out = []
    for d in ('/usr/share/applications', '/usr/local/share/applications'):
        for f in sorted(glob.glob(d + '/*.desktop')):
            kv, sect = {}, False
            for line in read(f).splitlines():
                if line.startswith('['):
                    sect = line.strip() == '[Desktop Entry]'
                elif sect and '=' in line:
                    k, v = line.split('=', 1)
                    kv.setdefault(k.strip(), v.strip())
            if kv.get('Type') != 'Application' or kv.get('NoDisplay') == 'true' or kv.get('Hidden') == 'true':
                continue
            if 'OnlyShowIn' in kv and 'XFCE' not in kv['OnlyShowIn']:
                continue
            out.append((f, kv))
    return out


ARP_DIR = os.environ.get('PANELESS_ARP_DIR', '/usr/lib/paneless/arp.d')


def provider_programs():
    """Run every executable in arp.d (in parallel, 30 s each) and merge their JSON lines.
    Returns None when there are no providers (-> dpkg fallback)."""
    def argv_of(path):
        if os.access(path, os.X_OK):
            return [path]
        try:                                   # copied without the x bit: run it through its #! line
            with open(path, 'rb') as fh:
                first = fh.readline(200).decode('utf-8', 'replace').strip()
        except OSError:
            return None
        return first[2:].split() + [path] if first.startswith('#!/') else None
    try:
        cmds = {os.path.join(ARP_DIR, n): argv_of(os.path.join(ARP_DIR, n)) for n in sorted(os.listdir(ARP_DIR))
                if not n.startswith('.') and os.path.isfile(os.path.join(ARP_DIR, n))}
    except OSError:
        return None
    exes = [e for e in sorted(cmds) if cmds[e]]
    if not exes:
        return None
    import threading
    res = {}

    def one(exe):
        try:
            res[exe] = subprocess.run(cmds[exe], capture_output=True, text=True, timeout=30).stdout
        except (OSError, subprocess.SubprocessError):
            res[exe] = ''
    th = [threading.Thread(target=one, args=(e,), daemon=True) for e in exes]
    for t in th:
        t.start()
    for t in th:
        t.join(35)
    out, seen = [], set()
    for exe in exes:
        for line in (res.get(exe) or '').splitlines():
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if not isinstance(r, dict) or not r.get('name') or r.get('id') in seen:
                continue
            seen.add(r.get('id'))
            last = 0
            if r.get('last_used'):
                try:
                    last = time.mktime(time.strptime(r['last_used'][:10], '%Y-%m-%d'))
                except ValueError:
                    last = 0
            out.append({'name': r['name'], 'pkg': r.get('id', r['name']), 'icon': r.get('icon') or 'application-x-executable',
                        'kb': int(r.get('size_bytes') or 0) // 1024, 'last': last,
                        'publisher': r.get('publisher') or '', 'version': r.get('version') or '',
                        'install_date': r.get('install_date') or '',
                        'uninstall': r.get('uninstall') or None, 'change': r.get('change') or None,
                        'confirm': r.get('confirm'), 'two': r.get('two'), 'repair': r.get('repair') or None, 'forget': r.get('forget') or None,
                        'support': r.get('support') if isinstance(r.get('support'), dict) else {}})
    return out


def programs():
    """[{name, pkg, icon, kb, last, ...}] - one entry per installed program."""
    mock = os.environ.get('PANELESS_APPWIZ_MOCK')
    if mock:
        with open(mock, encoding='utf-8') as f:
            return json.load(f)
    prov = provider_programs()
    if prov is not None:
        return prov
    if not shutil.which('dpkg-query'):
        return []
    ents = desktop_entries()
    owner = {}
    paths = [f for f, kv in ents]
    for i in range(0, len(paths), 200):
        for line in run(['dpkg-query', '-S'] + paths[i:i + 200], 20).splitlines():
            if ': ' in line:
                pk, path = line.split(': ', 1)
                owner[path.strip()] = pk.split(':')[0].split(',')[0].strip()
    info = {}
    for line in run(['dpkg-query', '-W', '-f', '${Package}\t${Installed-Size}\t${Priority}\t${Essential}\n'], 20).splitlines():
        p = line.split('\t')
        if len(p) == 4:
            info[p[0]] = (int(p[1] or 0), p[2], p[3])
    seen, out = set(), []
    for f, kv in ents:
        pk = owner.get(f)
        if not pk or pk in seen or pk.startswith('paneless') or pk not in info:
            continue
        kb, prio, ess = info[pk]
        if prio in ('required', 'important') or ess == 'yes':
            continue
        seen.add(pk)
        exe = (kv.get('Exec', '').split() or [''])[0]
        exe = shutil.which(exe) if exe else None
        try:
            last = os.stat(exe).st_atime if exe else 0
        except OSError:
            last = 0
        out.append({'name': kv.get('Name', pk), 'pkg': pk, 'icon': kv.get('Icon', 'application-x-executable'),
                    'kb': kb, 'last': last})
    return out


def installed(pkgs):
    mock = os.environ.get('PANELESS_APPWIZ_MOCK_INSTALLED')
    if mock is not None:
        return {p: p in mock.split(',') for p in pkgs}
    st = {}
    out = run(['dpkg-query', '-W', '-f', '${Package}\t${db:Status-Abbrev}\n'] + list(pkgs), 10) if shutil.which('dpkg-query') else ''
    for line in out.splitlines():
        p = line.split('\t')
        if len(p) == 2:
            st[p[0]] = p[1].startswith('ii')
    return {p: st.get(p, False) for p in pkgs}


# ----------------------------------------------------------------------------- places bar

def shown_path(p):
    """Real path -> the Win2K path Explorer shows for it (D:\\SETUP.EXE, C:\\home\\...)."""
    try:
        sys.path.insert(0, '/usr/lib/paneless-explorer')
        import shellns
        return shellns.to_win(p) or p
    except Exception:
        return p


def real_path(t):
    """Typed or shown Win2K path -> real path (POSIX paths pass through)."""
    if not t or t.startswith('/'):
        return t
    try:
        sys.path.insert(0, '/usr/lib/paneless-explorer')
        import shellns
        return shellns.from_win(t) or t
    except Exception:
        return t

class PlaceButton(Gtk.EventBox):
    """places.htc button: 32-px picture over white wrapped caption on threedshadow; the current
    place is drawn pressed with a lighter face (threedhighlight/darkshadow borders)."""

    def __init__(self, img, text, cb):
        super().__init__()
        a11y.live(self, lambda: ('toggle button', self.lbl.get_text(), 'p' + ('P' if self.sel else '')), lambda: self.cb())
        self.sel, self.hot, self.cb = False, False, cb
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        box.set_border_width(4); box.set_valign(Gtk.Align.START); box.set_margin_top(6)
        pic = image(img)
        box.pack_start(pic, False, False, 0)
        self.lbl = Gtk.Label(label=text, justify=Gtk.Justification.CENTER)
        self.lbl.set_line_wrap(True); self.lbl.set_max_width_chars(1)
        self.lbl.set_size_request(75, -1)
        box.pack_start(self.lbl, False, False, 0)
        self.add(box)
        self.set_visible_window(True)
        self.set_app_paintable(True)
        self.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK | Gdk.EventMask.BUTTON_PRESS_MASK)
        self.connect('draw', self.draw)
        self.connect('enter-notify-event', lambda *_: self.set_hot(True))
        self.connect('leave-notify-event', lambda *_: self.set_hot(False))
        self.connect('button-press-event', lambda *_: self.cb() or True)
        self.update()

    def set_hot(self, v):
        self.hot = v; self.queue_draw()

    def select(self, v):
        self.sel = v; self.update(); self.queue_draw()

    def update(self):
        col = '#ffffff'
        self.lbl.set_markup('<span foreground="%s">%s</span>' % (col, GLib.markup_escape_text(self.lbl.get_text())))

    def draw(self, w, cr):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        fill(cr, 0, 0, W, H, SHADOW)
        if self.sel:
            for y in range(H):                     # pressed: dithered threedface/threedshadow
                for x in range(y % 2, W, 2):
                    fill(cr, x, y, 1, 1, (160, 160, 160))
            fill(cr, 0, 0, W, 1, DKSHADOW); fill(cr, 0, 0, 1, H, DKSHADOW)
            fill(cr, 0, H - 1, W, 1, HILIGHT); fill(cr, W - 1, 0, 1, H, HILIGHT)
        elif self.hot:
            fill(cr, 0, 0, W, 1, HILIGHT); fill(cr, 0, 0, 1, H, HILIGHT)
            fill(cr, 0, H - 1, W, 1, DKSHADOW); fill(cr, W - 1, 0, 1, H, DKSHADOW)
        return False


# ----------------------------------------------------------------------------- program list (listbox.htc)
def row_icon(name, scale=1):
    """16-px program icon: icon-theme name or absolute png/svg path (providers may give either).
    Like the rest of the list (hidpi2), the 16-px bitmap is pixel-doubled at 2x when paneless_crisp exists."""
    from gi.repository import GdkPixbuf
    try:
        if name and name.startswith('/'):
            pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(name, 16, 16, True)
        else:
            pb = Gtk.IconTheme.get_default().load_icon(name or 'application-x-executable', 16,
                                                       Gtk.IconLookupFlags.FORCE_SIZE)
    except (GLib.Error, TypeError, AttributeError):
        return Gtk.Image.new_from_icon_name('application-x-executable', Gtk.IconSize.MENU)
    try:
        import paneless_crisp
        return paneless_crisp.image(pb)
    except ImportError:
        return Gtk.Image.new_from_pixbuf(pb)


class ProgramRow(Gtk.EventBox):
    def __init__(self, app, owner):
        super().__init__()
        a11y.live(self, lambda: ('list item', self.app['name'], 's'))
        self.app, self.owner = app, owner
        self.get_style_context().add_class('paneless-cpl2-appwiz-row')
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        top = Gtk.Box(spacing=0)
        top.set_border_width(0)
        ic = row_icon(app.get('icon'), self.get_scale_factor())
        ic.set_margin_start(5); ic.set_margin_end(5); ic.set_margin_top(4); ic.set_margin_bottom(2)
        top.pack_start(ic, False, False, 0)
        self.name = Gtk.Label(label=app['name'], xalign=0)
        self.name.set_ellipsize(Pango.EllipsizeMode.END)
        top.pack_start(self.name, True, True, 0)
        self.plabel = Gtk.Label(xalign=1); self.plabel.set_size_request(60, -1)
        self.pvalue = Gtk.Label(xalign=1); self.pvalue.set_size_request(70, -1); self.pvalue.set_margin_end(7)
        top.pack_start(self.plabel, False, False, 3); top.pack_start(self.pvalue, False, False, 0)
        self.box.pack_start(top, False, False, 0)
        # expanded part
        self.ext = Gtk.Grid(column_spacing=0, row_spacing=0)
        self.ext.set_no_show_all(True)
        self.props = []
        r = 0
        for lab, val in (('Size' if app['kb'] else '', human(app['kb'])), ('Used', used_label(app['last'])),
                         ('Last Used On', region.short_date(app['last']) if app['last'] else S('appwiz', 12304, 'Unknown'))):
            l1 = Gtk.Label(label=lab, xalign=1); l1.set_size_request(80, -1)
            l2 = Gtk.Label(label=val, xalign=1); l2.set_size_request(85, -1); l2.set_margin_end(7)
            self.ext.attach(l1, 1, r, 1, 1); self.ext.attach(l2, 2, r, 1, 1)
            self.props += [l1, l2]
            r += 1
        sp = Gtk.Box(orientation=Gtk.Orientation.VERTICAL); sp.set_hexpand(True)
        if app.get('publisher') or app.get('version') or app.get('support') or app.get('repair'):
            link = Gtk.EventBox()
            self.sup = Gtk.Label(xalign=0); self.sup.set_margin_start(26)
            self.sup.set_markup('<u>Click here for support information.</u>')
            link.add(self.sup); link.set_halign(Gtk.Align.START)
            link.connect('button-press-event', lambda *_: owner.support(self.app) or True)
            link.connect('realize', lambda w: w.get_window().set_cursor(
                Gdk.Cursor.new_from_name(w.get_display(), 'pointer')))
            sp.pack_start(link, False, False, 0)
        else:
            self.sup = None
        self.ext.attach(sp, 0, 0, 1, r)
        two = bool(app.get('two') or app.get('change'))     # remove.js: one button for a program with its own uninstaller only
        desc = Gtk.Label(label='To change this program or remove it from your computer, click Change or Remove.' if two
                         else 'To change this program or remove it from your computer, click Change/Remove.', xalign=0)
        desc.set_line_wrap(True); desc.set_max_width_chars(1); desc.set_hexpand(True)
        desc.set_margin_start(26); desc.set_margin_top(5); desc.set_margin_bottom(7)
        self.desc = desc
        hb = Gtk.Box(); hb.pack_start(desc, True, True, 0)
        for text, cb, w in (([('_Change', lambda *_: owner.change(self.app), 72), ('_Remove', lambda *_: owner.remove(self.app), 72)])
                            if two else [('_Change/Remove', lambda *_: owner.remove(self.app), 120)]):
            btn = Gtk.Button.new_with_mnemonic(text)
            btn.get_style_context().add_class('paneless-button'); btn.get_style_context().add_class('paneless-cpl2-sized')
            btn.set_size_request(w, 23)
            btn.set_valign(Gtk.Align.CENTER); btn.set_margin_end(5); btn.set_margin_start(0 if two and text == '_Remove' else 5)
            btn.connect('clicked', cb)
            if two and not app.get('change' if text == '_Change' else 'uninstall') and app.get('two'):
                btn.set_sensitive(False)            # the package does not allow it
            hb.pack_start(btn, False, False, 0)
        self.ext.attach(hb, 0, r, 3, 1)
        self.box.pack_start(self.ext, False, False, 0)
        self.add(self.box)
        self.set_visible_window(True); self.set_app_paintable(True)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.connect('button-press-event', lambda *_: owner.select(self) or False)
        self.connect('draw', self.paint_bg)
        self.set_index_prop(owner.sort_key())

    def set_index_prop(self, key):
        if key == 'size':
            self.plabel.set_text('Size'); self.pvalue.set_text(human(self.app['kb']))
        elif key == 'timesused':
            self.plabel.set_text('Used'); self.pvalue.set_text(used_label(self.app['last']))
        elif key == 'lastused':
            self.plabel.set_text('Last Used On')
            self.pvalue.set_text(region.short_date(self.app['last']) if self.app['last'] else '')
        else:
            self.plabel.set_text('Size'); self.pvalue.set_text(human(self.app['kb']))

    def expand(self, on):
        self.on = on
        if on:
            self.ext.set_no_show_all(False); self.ext.show_all(); self.ext.set_no_show_all(True)
        else:
            self.ext.hide()
        self.plabel.set_visible(not on); self.pvalue.set_visible(not on)
        col = '#%02x%02x%02x' % tuple(int(c) for c in (SELTEXT if on else WINTEXT))
        for l in [self.desc] + self.props:
            l.set_markup('<span foreground="%s">%s</span>' % (col, GLib.markup_escape_text(l.get_text())))
        if getattr(self, 'sup', None) is not None:
            self.sup.set_markup('<span foreground="%s"><u>Click here for support information.</u></span>' % col)
        self.name.set_markup(('<span foreground="%s"><b>%s</b></span>' if on else '<span foreground="%s">%s</span>')
                             % (col, GLib.markup_escape_text(self.app['name'])))
        self.queue_draw()

    def paint_bg(self, w, cr):
        fill(cr, 0, 0, w.get_allocated_width(), w.get_allocated_height(), NAVY if getattr(self, 'on', False) else WINDOW)
        return False


def ask_more(parent, names):
    """other packages go with it: say which, ask first"""
    d = Gtk.MessageDialog(transient_for=parent, modal=True, message_type=Gtk.MessageType.WARNING,
                          buttons=Gtk.ButtonsType.YES_NO, title='Add/Remove Programs',
                          text='These programs need it and will be removed too:\n\n%s\n\nDo you want to continue?'
                          % ', '.join(names))
    d.set_default_response(Gtk.ResponseType.NO)
    r = d.run(); d.destroy()
    return r == Gtk.ResponseType.YES


# ----------------------------------------------------------------------------- main window
class AddRemovePrograms(Gtk.Window):
    def __init__(self, pane=None):
        super().__init__(title=S('appwiz', 2001, 'Add/Remove Programs'))
        self.set_icon_name('paneless-appwiz') if Gtk.IconTheme.get_default().has_icon('paneless-appwiz') else None
        try:
            from cplbase import pixbuf
            pb = pixbuf('appwiz-1500-32', 'ico')
            if pb:
                self.set_icon(pb)
        except Exception:
            pass
        self.set_default_size(632, 452)
        self.connect('destroy', Gtk.main_quit)
        self.cur = None
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.add(outer)
        body = Gtk.Box()
        outer.pack_start(body, True, True, 0)
        # places bar
        bar = Gtk.EventBox()
        bar.override_background_color(Gtk.StateFlags.NORMAL, Gdk.RGBA(.5, .5, .5, 1))
        bar.set_size_request(87, -1)
        vb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        vb.set_border_width(2)
        bar.add(vb)
        self.places = [PlaceButton('appwiz-install-lg', 'Change or Remove Programs', lambda: self.show_pane('change')),
                       PlaceButton('appwiz-add-lg', 'Add New Programs', lambda: self.show_pane('add')),
                       PlaceButton('appwiz-config-lg', 'Add/Remove Windows Components', self.components),
                       PlaceButton('appwiz-defaults-lg', 'Set Program Access and Defaults', lambda: self.show_pane('defaults'))]
        for p in self.places:
            p.set_size_request(-1, 85)
            vb.pack_start(p, False, False, 0)
        self.shut = [n for n, name in (('change', 'NoRemovePage'), ('add', 'NoAddPage'), ('components', 'NoWindowsSetupPage')) if paneless_policy.on(name)]
        for p, n in zip(self.places, ('change', 'add', 'components', 'defaults')):
            if n in self.shut:                                  # gpedit.msc
                p.set_no_show_all(True)
        body.pack_start(bar, False, False, 0)
        # content (white, window colour)
        self.stack = Gtk.Stack()
        ev = Gtk.EventBox(); ev.override_background_color(Gtk.StateFlags.NORMAL, Gdk.RGBA(*[c / 255 for c in WINDOW]))
        ev.add(self.stack)
        body.pack_start(ev, True, True, 0)
        self.stack.add_named(self.build_change(), 'change')
        self.stack.add_named(self.build_add(), 'add')
        # footer: buttonface strip with Close (8em), 43 px high, padding 11
        foot = Gtk.Box()
        foot.set_size_request(-1, 43)
        close = Gtk.Button.new_with_mnemonic('Cl_ose')
        close.get_style_context().add_class('paneless-button'); close.get_style_context().add_class('paneless-cpl2-sized')
        close.set_size_request(86, 23)
        close.set_valign(Gtk.Align.CENTER); close.set_margin_end(11)
        close.connect('clicked', lambda *_: self.destroy())
        foot.pack_end(close, False, False, 0)
        self.close_b, self.okcancel = close, []
        for name, cb in (('Cancel', self.destroy), ('OK', self.defaults_ok)):          # they stand in for Close on the last page
            b = Gtk.Button.new_with_mnemonic(name)
            b.get_style_context().add_class('paneless-button'); b.get_style_context().add_class('paneless-cpl2-sized')
            b.set_size_request(75, 23); b.set_valign(Gtk.Align.CENTER); b.set_margin_end(11 if name == 'Cancel' else 6)
            b.connect('clicked', lambda _b, cb=cb: cb())
            b.set_no_show_all(True)
            foot.pack_end(b, False, False, 0)
            self.okcancel.append(b)
        outer.pack_start(foot, False, False, 0)
        self.show_all()
        first = next(n for n in ('change', 'add', 'defaults') if n not in self.shut)
        pane = first if pane in self.shut else pane
        self.show_pane('components' if pane == 'components' else pane or first)
        rows = self.lb.get_children()
        if rows:
            self.select(rows[0])
        if pane == 'components':
            GLib.idle_add(self.components)

    def show_pane(self, name):
        if name == 'components':
            name = next(n for n in ('change', 'add', 'defaults') if n not in self.shut)
        self.cur = name
        if name == 'defaults' and self.stack.get_child_by_name('defaults') is None:
            import progdefaults
            self.defaults = progdefaults.DefaultsPage()
            self.stack.add_named(self.defaults, 'defaults')
        for p, n in zip(self.places, ('change', 'add', 'components', 'defaults')):
            p.select(n == name)
        self.close_b.set_visible(name != 'defaults')
        for b in self.okcancel:
            b.set_visible(name == 'defaults')
        self.stack.set_visible_child_name(name)

    def defaults_ok(self):
        self.busy(True)
        done = self.defaults.apply()
        self.busy(False)
        if done:
            self.destroy()

    # ------------------------------------------------------------------ change or remove
    def sort_key(self):
        cb = getattr(self, 'sort', None)
        return cb.get_active_id() if cb else 'displayname'

    def build_change(self):
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        v.set_margin_start(11); v.set_margin_end(11); v.set_margin_top(11)
        head = Gtk.Box()
        head.pack_start(Gtk.Label(label='Currently installed programs:', xalign=0), False, False, 0)
        self.sort = Gtk.ComboBoxText.new_with_entry()
        w2kdlg.list_only(self.sort)
        self.sort.get_child().set_width_chars(1)
        for k, t in (('displayname', 'Name'), ('size', 'Size'), ('timesused', 'Frequency Of Use'), ('lastused', 'Date Last Used')):
            self.sort.append(k, t)
        self.sort.set_active_id('displayname')
        self.sort.set_size_request(150, 21)
        sl = Gtk.Label.new_with_mnemonic('_Sort by:'); sl.set_mnemonic_widget(self.sort.get_child())
        head.pack_end(self.sort, False, False, 0)
        head.pack_end(sl, False, False, 3)
        head.set_margin_bottom(5)
        v.pack_start(head, False, False, 0)
        self.lb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.lb.set_can_focus(True)
        self.lb.connect('key-press-event', self.on_key)
        lbev = Gtk.EventBox(); lbev.override_background_color(Gtk.StateFlags.NORMAL, Gdk.RGBA(*[c / 255 for c in WINDOW]))
        lbev.add(self.lb)
        sw = Gtk.ScrolledWindow()
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.ALWAYS)
        sw.get_style_context().add_class('paneless-sunken')
        vp = Gtk.Viewport(); vp.set_shadow_type(Gtk.ShadowType.NONE)
        vp.add(lbev); sw.add(vp)
        self.lb.set_focus_vadjustment(sw.get_vadjustment())
        v.pack_start(sw, True, True, 0)
        v.pack_start(Gtk.Box(), False, False, 5)
        self.apps = sorted(programs(), key=lambda a: a['name'].lower())
        self.fill_list()
        self.sort.connect('changed', lambda *_: self.fill_list())
        return v

    def fill_list(self):
        for r in self.lb.get_children():
            self.lb.remove(r)
        k = self.sort_key()
        key = {'size': lambda a: -a['kb'], 'timesused': lambda a: -(a['last'] or 0),
               'lastused': lambda a: -(a['last'] or 0)}.get(k, lambda a: a['name'].lower())
        for a in sorted(self.apps, key=key):
            self.lb.pack_start(ProgramRow(a, self), False, False, 0)
        self.lb.show_all()
        rows = self.lb.get_children()
        for r in rows:
            r.expand(False)
        was = getattr(getattr(self, 'sel_row', None), 'app', {}).get('pkg')
        self.sel_row = None
        if rows:
            self.select(next((r for r in rows if r.app.get('pkg') == was), rows[0]))      # the chosen program stays chosen

    def select(self, row):
        self.sel_row = row
        for r in self.lb.get_children():
            r.expand(r is row)
        self.lb.grab_focus()

    def on_key(self, w, ev):
        rows = self.lb.get_children()
        if not rows or self.sel_row not in rows:
            return False
        i = rows.index(self.sel_row)
        d = {Gdk.KEY_Down: 1, Gdk.KEY_Up: -1}.get(ev.keyval)
        if d:
            self.select(rows[max(0, min(len(rows) - 1, i + d))]); return True
        if ev.keyval == Gdk.KEY_Delete:
            self.remove(self.sel_row.app); return True
        return False

    def run_argv(self, argv):
        """Run a provider's Change/Remove command; the list refreshes when it exits."""
        if DRY:
            log('would run:', ' '.join(argv))
            return
        self.busy(True)
        try:
            pid, *_ = GLib.spawn_async(argv, flags=GLib.SpawnFlags.SEARCH_PATH | GLib.SpawnFlags.DO_NOT_REAP_CHILD)
        except GLib.Error as e:
            self.busy(False)
            message(self, S('appwiz', 2011, 'Windows could not run the installation program.') + '\n\n' + e.message,
                    title='Add/Remove Programs')
            return

        def exited(pid, status):
            GLib.spawn_close_pid(pid)
            self.busy(False)
            self.apps = sorted(programs(), key=lambda a: a['name'].lower())
            self.fill_list()
        GLib.child_watch_add(GLib.PRIORITY_DEFAULT, pid, exited)

    def change(self, app):
        if app.get('change'):
            self.run_argv(list(app['change']))

    def support(self, app):
        """Support Info (appwiz): name, publisher, version, install date; Close."""
        d = Gtk.Dialog(title='Support Info', transient_for=self, modal=True)
        d.set_resizable(False)
        box = d.get_content_area(); box.set_border_width(11); box.set_spacing(8)
        top = Gtk.Box(spacing=10)
        top.pack_start(row_icon(app.get('icon'), self.get_scale_factor()), False, False, 0)
        nl = Gtk.Label(xalign=0); nl.set_markup('<b>%s</b>' % GLib.markup_escape_text(app['name']))
        top.pack_start(nl, False, False, 0)
        box.pack_start(top, False, False, 0)
        box.pack_start(Gtk.Label(label='Use the following information to get technical support for %s.' % app['name'],
                                 xalign=0), False, False, 0)
        g = Gtk.Grid(column_spacing=24, row_spacing=4); g.set_margin_start(26)
        # order and names of support.htm in the CD's appwiz.cpl; a line without a value is left out
        sup = app.get('support') or {}
        rows = [('Publisher:', app.get('publisher', ''), sup.get('supporturl')), ('Version:', app.get('version', ''), None),
                ('Contact:', sup.get('contact'), None), ('Support Information:', sup.get('helpurl'), sup.get('helpurl')),
                ('' if sup.get('helpurl') else 'Support Information:', sup.get('helpphone'), None),
                ('Readme:', sup.get('readmeurl'), sup.get('readmeurl')), ('Product Updates:', sup.get('updateinfourl'), sup.get('updateinfourl')),
                ('Product ID:', sup.get('productid'), None), ('Registered Company:', sup.get('regcompany'), None),
                ('Registered Owner:', sup.get('regowner'), None), ('Comments:', sup.get('comments'), None)]
        for i, (a, v, url) in enumerate(r for r in rows if r[1]):
            g.attach(Gtk.Label(label=a, xalign=0, yalign=0), 0, i, 1, 1)
            l = Gtk.Label(xalign=0, yalign=0); l.set_line_wrap(True); l.set_max_width_chars(44)
            if url and re.match(r'(https?|ftp|mailto):', url, re.I):       # a web or mail address: nothing else is started from here
                l.set_markup('<span foreground="#0000ff"><u>%s</u></span>' % GLib.markup_escape_text(v))
                e = Gtk.EventBox(); e.add(l); e.set_halign(Gtk.Align.START)
                e.connect('button-press-event', lambda _w, _e, u=url: bool(GLib.spawn_async(['exo-open', u], flags=GLib.SpawnFlags.SEARCH_PATH)))
                e.connect('realize', lambda w: w.get_window().set_cursor(Gdk.Cursor.new_from_name(w.get_display(), 'pointer')))
                l = e
            else:
                l.set_text(v); l.set_selectable(True); l.set_can_focus(False)
            g.attach(l, 1, i, 1, 1)
        box.pack_start(g, False, False, 0)
        if app.get('repair'):
            hb = Gtk.Box(spacing=12); hb.set_margin_top(6)
            t = Gtk.Label(xalign=0)
            t.set_markup('If this program is not working properly you may reinstall it\nby clicking <b>Repair</b>.')
            hb.pack_start(t, True, True, 0)
            rb = Gtk.Button.new_with_mnemonic('_Repair')
            rb.get_style_context().add_class('paneless-button'); rb.set_size_request(75, 23); rb.set_valign(Gtk.Align.CENTER)
            rb.connect('clicked', lambda *_: self.run_argv(list(app['repair'])))
            hb.pack_start(rb, False, False, 0)
            box.pack_start(hb, False, False, 0)
        b = d.add_button('Close', Gtk.ResponseType.CLOSE)
        b.get_style_context().add_class('paneless-button'); b.set_size_request(75, 23)
        d.show_all(); b.grab_focus(); d.run(); d.destroy()

    def remove(self, app):
        if app.get('forget'):                               # the program's own uninstaller is no longer there
            d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.WARNING, buttons=Gtk.ButtonsType.YES_NO,
                                  title=S('appwiz', 2030, 'Uninstaller Error'),
                                  text=S('appwiz', 2031, 'An error occurred while trying to remove %1. It may have already been uninstalled.\\n\\n'
                                         'Would you like to remove %2 from the Add/Remove programs list?')
                                  .replace('\\n', '\n').replace('%1', app['name']).replace('%2', app['name']))
            r = d.run(); d.destroy()
            if r == Gtk.ResponseType.YES:
                self.run_argv(list(app['forget']))
            return
        argv = list(app.get('uninstall') or [])
        ask = app.get('confirm')
        if ask is None:
            ask = not argv or os.path.basename(argv[0]) == 'paneless-pkgsetup'
        if ask:
            d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION,
                                  buttons=Gtk.ButtonsType.YES_NO, title='Add/Remove Programs',
                                  text=S('appwiz', 12325, 'Are you sure you want to remove %s from your computer?')
                                  .replace('%s', app['name']))
            r = d.run(); d.destroy()
            if r != Gtk.ResponseType.YES:
                return
        if argv:
            self.run_argv(argv)
            return
        self.busy(True)
        rc, out = packages.change([app['pkg']], False, lambda more: ask_more(self, more))
        self.busy(False)
        if rc == 1 and not out:
            return
        if rc == 0:
            if not DRY:
                self.apps = [a for a in self.apps if a['pkg'] != app['pkg']]
            self.fill_list()
        else:
            message(self, S('appwiz', 2031, 'An error occurred while trying to remove %1.').replace('%1', app['name'])
                    .replace('%2', app['name']).split('\\n')[0] + '\n\n' + out.strip()[-400:], title=S('appwiz', 2030, 'Uninstaller Error'))

    def busy(self, on):
        w = self.get_window()
        if w:
            w.set_cursor(Gdk.Cursor.new_for_display(w.get_display(), Gdk.CursorType.WATCH) if on else None)
        while Gtk.events_pending():
            Gtk.main_iteration()

    # ------------------------------------------------------------------ add new programs
    def build_add(self):
        g = Gtk.Grid(column_spacing=0, row_spacing=0)
        g.set_margin_start(11); g.set_margin_end(11); g.set_margin_top(11)

        def section(row, title, img, desc, btn, cb, pad):
            h = Gtk.Label(label=title, xalign=0, yalign=0)
            h.set_margin_bottom(5); h.set_margin_top(pad)
            g.attach(h, 0, row, 3, 1)
            pic = image(img); pic.set_valign(Gtk.Align.START); pic.set_margin_end(5)
            g.attach(pic, 0, row + 1, 1, 1)
            d = Gtk.Label(label=desc, xalign=0, yalign=0)
            d.set_line_wrap(True); d.set_max_width_chars(1); d.set_hexpand(True)
            d.set_margin_start(13); d.set_margin_end(13)
            g.attach(d, 1, row + 1, 1, 1)
            b = Gtk.Button.new_with_mnemonic(btn)
            b.get_style_context().add_class('paneless-button'); b.get_style_context().add_class('paneless-cpl2-sized')
            b.set_size_request(96, 23); b.set_valign(Gtk.Align.START)
            b.connect('clicked', lambda *_: cb())
            g.attach(b, 2, row + 1, 1, 1)
        if not paneless_policy.on('NoAddFromCDorFloppy'):
            section(0, 'Add a program from CD-ROM or floppy disk', 'appwiz-install-lg',
                    'To add a program from a CD-ROM or floppy disk, click CD or Floppy.', 'CD or _Floppy', self.cd_wizard, 0)
        if not paneless_policy.on('NoAddFromInternet'):
            section(2, 'Add programs from Microsoft', 'appwiz-winupd-lg',
                    'To add new Windows features, device drivers, and system updates over the Internet, click Windows Update.',
                    'Windows _Update', lambda: dry_spawn(['paneless-windowsupdate']), 20)
        return g

    def cd_wizard(self):
        """Install Program From Floppy Disk or CD-ROM -> Run Installation Program (appwiz DIALOG 300/301)."""
        d = Gtk.Dialog(title='Install Program From Floppy Disk or CD-ROM', transient_for=self, modal=True)
        d.set_resizable(False)
        area = d.get_content_area(); area.set_border_width(0)
        custom = {1019: lambda c: image('wizard-appwiz')}
        p1 = w2kdlg.DlgPage('appwiz', '300', custom=custom)
        p1.text(1012, S('appwiz', 2008, 'Insert the product\'s first installation floppy disk or CD-ROM, and then click Next.'))
        p1.hide(1006)
        p2 = w2kdlg.DlgPage('appwiz', '301', custom=custom)
        p2.text(1012, 'If this is the correct installation program, click Finish. To search for the installation program, click Browse.')
        st = Gtk.Stack(); st.add_named(p1, '1'); st.add_named(p2, '2')
        area.pack_start(st, False, False, 0)
        sep = w2kdlg.Etched('horz'); sep.set_size_request(-1, 2)
        area.pack_start(sep, False, False, 0)
        bb = Gtk.Box(spacing=0); bb.set_border_width(11)
        back = Gtk.Button.new_with_mnemonic('< _Back'); nxt = Gtk.Button.new_with_mnemonic('_Next >')
        cancel = Gtk.Button(label='Cancel')
        for b in (back, nxt, cancel):
            b.get_style_context().add_class('paneless-button'); b.get_style_context().add_class('paneless-cpl2-sized'); b.set_size_request(75, 23)
        bb.pack_end(cancel, False, False, 0); bb.pack_end(Gtk.Box(), False, False, 4)
        bb.pack_end(nxt, False, False, 0); bb.pack_end(back, False, False, 0)
        area.pack_start(bb, False, False, 0)
        back.set_sensitive(False)

        def browse():
            fc = Gtk.FileChooserDialog(title=S('appwiz', 2016, 'Browse'), transient_for=d, action=Gtk.FileChooserAction.OPEN)
            fc.add_buttons('Cancel', Gtk.ResponseType.CANCEL, '_Open', Gtk.ResponseType.ACCEPT)
            f = Gtk.FileFilter(); f.set_name('Setup Programs')
            for pat in SETUP_PATTERNS:
                f.add_pattern(pat); f.add_pattern(pat.upper())
            fc.add_filter(f)
            fa = Gtk.FileFilter(); fa.set_name('All Files'); fa.add_pattern('*'); fc.add_filter(fa)
            for m in sorted(glob.glob('/media/*/*') + glob.glob('/run/media/*/*')):
                fc.set_current_folder(m); break
            if fc.run() == Gtk.ResponseType.ACCEPT:
                p2.text(1003, shown_path(fc.get_filename()))
            fc.destroy()
        p2.click(1004, browse)

        def go_next(*_):
            if st.get_visible_child_name() == '1':
                st.set_visible_child_name('2'); back.set_sensitive(True); nxt.set_label('Finish')
                d.set_title('Run Installation Program')
                found = []
                for m in sorted(glob.glob('/media/*/*') + glob.glob('/run/media/*/*')):
                    for pat in ('[Ss]etup.exe', '[Ii]nstall.exe', '*.msi') + SETUP_PATTERNS:
                        found += sorted(glob.glob(os.path.join(m, pat)))
                if found and not p2.text(1003):
                    p2.text(1003, shown_path(found[0]))
            else:
                path = real_path(p2.text(1003).strip())
                if not path or not os.path.exists(path):
                    message(d, S('appwiz', 2003, 'The file %1 cannot be found.').replace('%1', path or '""'), title='Run Installation Program')
                    return
                d.hide()
                low = path.lower()
                if low.endswith(tuple(p[1:] for p in SETUP_PATTERNS)) and shutil.which('paneless-pkgsetup'):
                    self.run_argv(['paneless-pkgsetup', path])          # pkginstall/ Setup Wizard
                else:                                                 # .exe/.msi/... -> wine/ handler
                    self.run_argv(['xdg-open', path])
                d.response(Gtk.ResponseType.OK)

        def go_back(*_):
            st.set_visible_child_name('1'); back.set_sensitive(False); nxt.set_label('_Next >')
            d.set_title('Install Program From Floppy Disk or CD-ROM')
        nxt.connect('clicked', go_next); back.connect('clicked', go_back)
        cancel.connect('clicked', lambda *_: d.response(Gtk.ResponseType.CANCEL))
        d.show_all()
        d.run(); d.destroy()

    # ------------------------------------------------------------------ Windows Components Wizard
    def components(self):
        ComponentsWizard(self)


class ComponentsWizard(Gtk.Dialog):
    """Windows Components Wizard (sysocmgr): checkbox list of components, description, disk space,
    Details...; Next applies the differences through PackageKit."""

    def __init__(self, parent):
        super().__init__(title='Windows Components Wizard', transient_for=parent, modal=True)
        self.set_resizable(False)
        self.parent_win = parent
        try:
            with open(os.path.join(SHARE, 'components.json'), encoding='utf-8') as f:
                self.comps = json.load(f)
        except (OSError, ValueError):
            self.comps = []
        pk = [s[1] for c in self.comps for s in c['sub']]
        self.inst = installed(pk)
        self.want = dict(self.inst)
        area = self.get_content_area(); area.set_border_width(0); area.set_spacing(0)
        # white header band: title, subtitle, icon
        hdr = Gtk.EventBox(); hdr.override_background_color(Gtk.StateFlags.NORMAL, Gdk.RGBA(*[c / 255 for c in WINDOW]))
        hb = Gtk.Box(); hb.set_size_request(-1, 58)
        tv = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        tv.set_margin_start(22); tv.set_margin_top(10)
        self.h1 = Gtk.Label(xalign=0); self.h2 = Gtk.Label(xalign=0); self.h2.set_margin_start(15); self.h2.set_margin_top(3)
        tv.pack_start(self.h1, False, False, 0); tv.pack_start(self.h2, False, False, 0)
        hb.pack_start(tv, True, True, 0)
        ic = win_icon('appwiz-1503', 32) if os.path.exists(os.path.join(SHARE, 'ico', 'appwiz-1503-32.png')) else image('appwiz-config-lg')
        ic.set_margin_end(10); ic.set_valign(Gtk.Align.CENTER)
        hb.pack_end(ic, False, False, 0)
        hdr.add(hb)
        area.pack_start(hdr, False, False, 0)
        s1 = w2kdlg.Etched('horz'); s1.set_size_request(-1, 2); area.pack_start(s1, False, False, 0)
        self.st = Gtk.Stack(); self.st.set_size_request(477, 270)
        area.pack_start(self.st, True, True, 0)
        self.st.add_named(self.page_list(), 'list')
        self.st.add_named(self.page_progress(), 'progress')
        self.st.add_named(self.page_done(), 'done')
        s2 = w2kdlg.Etched('horz'); s2.set_size_request(-1, 2); area.pack_start(s2, False, False, 0)
        bb = Gtk.Box(); bb.set_border_width(11)
        self.back = Gtk.Button.new_with_mnemonic('< _Back'); self.next = Gtk.Button.new_with_mnemonic('_Next >')
        self.cancel = Gtk.Button(label='Cancel')
        for b in (self.back, self.next, self.cancel):
            b.get_style_context().add_class('paneless-button'); b.get_style_context().add_class('paneless-cpl2-sized'); b.set_size_request(75, 23)
        bb.pack_end(self.cancel, False, False, 0); bb.pack_end(Gtk.Box(), False, False, 4)
        bb.pack_end(self.next, False, False, 0); bb.pack_end(self.back, False, False, 0)
        area.pack_start(bb, False, False, 0)
        self.back.set_sensitive(False)
        self.next.connect('clicked', self.on_next)
        self.cancel.connect('clicked', lambda *_: self.destroy())
        self.set_header('Windows Components', 'You can add or remove components of Windows 2000.')
        self.show_all()
        self.next.set_can_default(True); self.next.grab_default()

    def set_header(self, a, b):
        self.h1.set_markup('<b>%s</b>' % GLib.markup_escape_text(a))
        self.h2.set_text(b)

    def state(self, c):
        v = [self.want[s[1]] for s in c['sub']]
        return 'all' if all(v) else 'none' if not any(v) else 'some'

    def page_list(self):
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        v.set_margin_start(22); v.set_margin_end(22); v.set_margin_top(8)
        l = Gtk.Label(xalign=0, label='To add or remove a component, click the checkbox. A shaded box means that only part of the '
                                      'component will be installed. To see what\'s included in a component, click Details.')
        l.set_line_wrap(True); l.set_max_width_chars(1)
        v.pack_start(l, False, False, 0)
        v.pack_start(Gtk.Label(label='Components:', xalign=0), False, False, 0)
        self.store = Gtk.ListStore(bool, bool, str, str, int)
        tvw = Gtk.TreeView(model=self.store); tvw.set_headers_visible(False)
        tr = Gtk.CellRendererToggle(); tr.connect('toggled', self.on_toggle)
        col = Gtk.TreeViewColumn(); col.pack_start(tr, False)
        col.add_attribute(tr, 'active', 0); col.add_attribute(tr, 'inconsistent', 1)
        tx = Gtk.CellRendererText(); col.pack_start(tx, True); col.add_attribute(tx, 'text', 2)
        col.set_expand(True)
        tvw.append_column(col)
        sz = Gtk.CellRendererText(xalign=1.0)
        tvw.append_column(Gtk.TreeViewColumn('', sz, text=3))
        for i, c in enumerate(self.comps):
            self.store.append([False, False, c['name'], '', i])
        self.refresh()
        sw = Gtk.ScrolledWindow(); sw.set_shadow_type(Gtk.ShadowType.IN); sw.add(tvw); sw.set_size_request(-1, 110)
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        v.pack_start(sw, False, False, 0)
        self.tv = tvw
        g = Gtk.Grid(column_spacing=8, row_spacing=2)
        self.desc = Gtk.Label(xalign=0, yalign=0); self.desc.set_line_wrap(True); self.desc.set_max_width_chars(1)
        self.desc.set_size_request(-1, 28); self.desc.set_hexpand(True)
        g.attach(Gtk.Label(label='Description:', xalign=0, yalign=0), 0, 0, 1, 1); g.attach(self.desc, 1, 0, 2, 1)
        self.req = Gtk.Label(xalign=1); self.avail = Gtk.Label(xalign=1)
        g.attach(Gtk.Label(label='Total disk space required:', xalign=0), 0, 1, 1, 1); g.attach(self.req, 1, 1, 1, 1)
        g.attach(Gtk.Label(label='Space available on disk:', xalign=0), 0, 2, 1, 1); g.attach(self.avail, 1, 2, 1, 1)
        det = Gtk.Button.new_with_mnemonic('_Details...'); det.get_style_context().add_class('paneless-button'); det.get_style_context().add_class('paneless-cpl2-sized')
        det.set_size_request(75, 23); det.set_halign(Gtk.Align.END); det.set_valign(Gtk.Align.END)
        det.connect('clicked', lambda *_: self.details())
        g.attach(det, 2, 1, 1, 2)
        v.pack_start(g, False, False, 0)
        self.refresh()
        tvw.get_selection().connect('changed', lambda *_: self.on_sel())
        tvw.get_selection().select_path(Gtk.TreePath.new_first())
        try:
            stv = os.statvfs('/')
            self.avail.set_text('%.1f MB' % (stv.f_bavail * stv.f_frsize / 1048576.0))
        except OSError:
            self.avail.set_text('')
        return v

    def refresh(self):
        need = 0.0
        for row in self.store:
            c = self.comps[row[4]]
            s = self.state(c)
            row[0], row[1] = s == 'all', s == 'some'
            row[3] = '%.1f MB' % sum(x[2] for x in c['sub'])
            need += sum(x[2] for x in c['sub'] if self.want[x[1]] and not self.inst[x[1]])
        if hasattr(self, 'req'):
            self.req.set_text('%.1f MB' % need)

    def on_toggle(self, r, path):
        c = self.comps[self.store[path][4]]
        on = self.state(c) != 'all'
        for s in c['sub']:
            self.want[s[1]] = on
        self.refresh()

    def on_sel(self):
        m, it = self.tv.get_selection().get_selected()
        if it:
            self.desc.set_text(self.comps[m[it][4]]['desc'])

    def details(self):
        m, it = self.tv.get_selection().get_selected()
        if not it:
            return
        c = self.comps[m[it][4]]
        d = Gtk.Dialog(title=c['name'], transient_for=self, modal=True)
        d.add_buttons('OK', Gtk.ResponseType.OK, 'Cancel', Gtk.ResponseType.CANCEL)
        box = d.get_content_area(); box.set_border_width(11); box.set_spacing(6)
        box.add(Gtk.Label(label='To add or remove a component, click the check box.', xalign=0))
        box.add(Gtk.Label(label='Subcomponents of %s:' % c['name'], xalign=0))
        checks = []
        for name, pkg, mb in c['sub']:
            cb = Gtk.CheckButton(label='%s    %.1f MB' % (name, mb)); cb.set_active(self.want[pkg])
            box.add(cb); checks.append((pkg, cb))
        d.show_all()
        if d.run() == Gtk.ResponseType.OK:
            for pkg, cb in checks:
                self.want[pkg] = cb.get_active()
            self.refresh()
        d.destroy()

    def page_progress(self):
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        v.set_margin_start(44); v.set_margin_end(44); v.set_margin_top(20)
        self.status = Gtk.Label(xalign=0, label='Please wait while Setup configures the components.')
        self.bar = Gtk.ProgressBar()
        v.pack_start(Gtk.Label(label='Status:', xalign=0), False, False, 0)
        v.pack_start(self.status, False, False, 0); v.pack_start(self.bar, False, False, 0)
        return v

    def page_done(self):
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        v.set_margin_start(22); v.set_margin_top(20)
        self.result = Gtk.Label(xalign=0, label='You have successfully completed the Windows Components Wizard.')
        v.pack_start(self.result, False, False, 0)
        v.pack_start(Gtk.Label(xalign=0, label='To close this wizard, click Finish.'), False, False, 0)
        return v

    def on_next(self, *_):
        page = self.st.get_visible_child_name()
        if page == 'done':
            self.destroy(); return
        if page != 'list':
            return
        add = [p for p, v in self.want.items() if v and not self.inst[p]]
        rem = [p for p, v in self.want.items() if not v and self.inst[p]]
        self.set_header('Configuring Components', 'Setup is making the configuration changes you requested.')
        self.st.set_visible_child_name('progress')
        self.next.set_sensitive(False); self.back.set_sensitive(False); self.cancel.set_sensitive(False)
        steps = ([(True, add)] if add else []) + ([(False, rem)] if rem else [])
        errors, stopped = [], False
        for i, (install, names) in enumerate(steps):
            self.status.set_text('Installing components...' if install else 'Removing components...')
            self.bar.set_fraction(i / float(len(steps)))
            while Gtk.events_pending():
                Gtk.main_iteration()
            rc, out = packages.change(names, install, lambda more: ask_more(self, more),
                                      lambda f, i=i: self.bar.set_fraction((i + f) / float(len(steps))))
            if rc != 0:
                stopped = True
                if out:
                    errors.append(out.strip()[-300:])
        self.bar.set_fraction(1.0)
        if errors:
            message(self, 'Setup could not configure all components.\n\n' + '\n'.join(errors), Gtk.MessageType.WARNING, title='Windows Components Wizard')
        if stopped:
            self.result.set_text('Some of the components were not changed.')
        self.set_header('Completing the Windows Components Wizard', '')
        self.st.set_visible_child_name('done')
        self.next.set_label('Finish'); self.next.set_sensitive(True)
        self.next.set_can_default(True); self.next.grab_default(); self.next.grab_focus()
