"""Fonts folder (large fontext "TT"/"O"/"A" icons; File > Install New Font copies into
~/.local/share/fonts) and the Win2K font viewer (fontview.exe: Done / Print, typeface name, file
size, version, character set and the 12..72 point "The quick brown fox" samples)."""
import ctypes
import os
import shutil
import subprocess

from cplbase import Gtk, Gdk, GLib, Pango, DRY, act, run, log, message, pixbuf
from gi.repository import PangoCairo
from printers import FolderWindow
from fontinfo import USER_FONTS, font_list, icon_for

SIZES = (12, 18, 24, 36, 48, 60, 72)


# The Fonts folder is an Explorer folder now (shellfolders/); this window is its fallback.
class FontsFolder(FolderWindow):
    def __init__(self, *_):
        super().__init__('Fonts', 'fontext-1-32', [
            ('_File', [('_Open', lambda: self.activate(self.selected())), ('_Print', lambda: self.print_sel()), None,
                       ('_Install New Font...', self.install), None, ('_Close', self.destroy)]),
            ('_Edit', [('Select _All', lambda: self.iv.select_all())]),
            ('_View', [('_Refresh', self.reload)]),
            ('_Help', [('_About Windows', lambda: subprocess.Popen(['winver']) if shutil.which('winver') else None)]),
        ])
        self.set_default_size(600, 420)
        self.reload()
        self.show_all()

    def reload(self):
        self.store.clear()
        for name, f, fam, sty in font_list():
            self.add_item(icon_for(f), name, f)
        self.status.set_text('%d font(s)' % len(self.store))

    def activate(self, f):
        if f:
            FontViewer(f, modal_parent=self)

    def print_sel(self):
        f = self.selected()
        if f:
            FontViewer(f, modal_parent=self).print_sample()

    def install(self):
        add_fonts(self)
        self.reload()


def add_fonts(parent=None):
    d = Gtk.FileChooserDialog(title='Add Fonts', transient_for=parent, action=Gtk.FileChooserAction.OPEN)
    d.add_buttons('Close', Gtk.ResponseType.CANCEL, 'OK', Gtk.ResponseType.ACCEPT)
    d.set_select_multiple(True)
    flt = Gtk.FileFilter(); flt.set_name('Font files')
    for pat in ('*.ttf', '*.TTF', '*.otf', '*.OTF', '*.ttc', '*.pfb', '*.fon'):
        flt.add_pattern(pat)
    d.add_filter(flt)
    files = d.get_filenames() if d.run() == Gtk.ResponseType.ACCEPT else []
    d.destroy()
    if not files:
        return
    for f in files:
        dst = os.path.join(USER_FONTS, os.path.basename(f))
        if os.path.exists(dst):
            message(parent, 'The %s font is already installed.\n\nTo install a new version, first remove the old version.'
                    % os.path.basename(f), title='Windows Fonts Folder')
            continue
        if DRY:
            log('would copy', f, '->', dst)
        else:
            os.makedirs(USER_FONTS, exist_ok=True)
            shutil.copy2(f, dst)
    act(['fc-cache', '-f', USER_FONTS])


def add_fonts_cmd(*_):
    """ment2k-cpl2 addfonts: File > Install New Font of the Explorer folder"""
    add_fonts()


def font_view(path='', name='', family='', *opts):
    """ment2k-cpl2 fontview FILE [NAME FAMILY] [--print]; NAME is the Windows name of a font that
    fontconfig supplies from another file (Arial -> Liberation Sans)"""
    if name.startswith('--'):
        name, opts = '', (name,)
    if not load_font(path):
        message(None, "The requested file %s was not a valid font file." % os.path.basename(path), Gtk.MessageType.ERROR, 'Windows Font Viewer')
        return None
    w = FontViewer(path, name=name, family=family)
    if '--print' in opts:
        GLib.idle_add(lambda: [w.print_sample(), w.destroy()] and False)
    return w


def load_font(path):
    """Let this program use the font in FILE without installing it; False = no font in it. Without this, a file that is
    not installed (or damaged) would show a sample of some other font."""
    if not run(['fc-scan', '--format', '%{family[0]}\n', path], 10).strip():
        return False
    try:
        fc = ctypes.CDLL('libfontconfig.so.1'); fc.FcConfigAppFontAddFile.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        fc.FcConfigAppFontAddFile(None, os.fsencode(os.path.abspath(path)))
        pg = ctypes.CDLL('libpangoft2-1.0.so.0'); pg.pango_fc_font_map_config_changed.argtypes = [ctypes.c_void_p]
        pg.pango_fc_font_map_config_changed(hash(PangoCairo.FontMap.get_default()))
    except (OSError, AttributeError) as e:
        log('font not loaded', e)
    return True


class FontViewer(Gtk.Window):
    def __init__(self, path, modal_parent=None, name='', family=''):
        super().__init__()
        self.path = path
        q = run(['fc-scan', '--format', '%{family[0]}\t%{style[0]}\t%{fontversion}\n', path], 10).splitlines()
        p = (q[0].split('\t') if q else [os.path.basename(path), '', '']) + ['', '', '']
        self.family, self.style = p[0], p[1]
        try:
            ver = int(p[2]) / 65536.0 if p[2] else 0
        except ValueError:
            ver = 0
        self.version = 'Version %.2f' % ver if ver else 'Version information not available.'
        kind = ' (TrueType)' if path.lower().endswith('.ttf') else ' (OpenType)' if path.lower().endswith('.otf') else ''
        if name and family:
            self.family, self.style = family, name[len(family):].strip() if name.startswith(family) else ''
        self.title_text = (self.family + ('' if self.style in ('Regular', '') else ' ' + self.style) + kind)
        self.set_title(self.title_text)
        pb = pixbuf(icon_for(path), 'ico')
        if pb:
            self.set_icon(pb)
        if modal_parent:
            self.set_transient_for(modal_parent)
        else:
            self.connect('destroy', Gtk.main_quit)
        self.set_default_size(620, 560)
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.add(v)
        bar = Gtk.Box(spacing=4); bar.set_border_width(4)
        for label, cb in (('Done', self.destroy), ('Print', self.print_sample)):
            b = Gtk.Button(label=label); b.get_style_context().add_class('ment2k-button')
            b.get_style_context().add_class('ment2k-cpl2-sized'); b.set_size_request(75, 23)
            b.connect('clicked', lambda w, cb=cb: cb())
            bar.pack_start(b, False, False, 0)
        v.pack_start(bar, False, False, 0)
        self.da = Gtk.DrawingArea()
        self.da.set_size_request(600, 920)
        self.da.connect('draw', lambda w, cr: self.render(cr, w.get_allocated_width()) or True)
        ev = Gtk.EventBox(); ev.override_background_color(Gtk.StateFlags.NORMAL, Gdk.RGBA(1, 1, 1, 1)); ev.add(self.da)
        sw = Gtk.ScrolledWindow(); sw.add(ev); sw.get_style_context().add_class('ment2k-sunken')
        v.pack_start(sw, True, True, 0)
        self.show_all()

    def render(self, cr, width):
        cr.set_source_rgb(1, 1, 1); cr.paint(); cr.set_source_rgb(0, 0, 0)
        y = 8

        def line(text, fam, size, bold=False, x=10):
            nonlocal y
            lay = PangoCairo.create_layout(cr)
            fd = Pango.FontDescription()
            fd.set_family(fam); fd.set_absolute_size(size * Pango.SCALE * 96 / 72.0)
            if bold:
                fd.set_weight(Pango.Weight.BOLD)
            if fam == self.family and self.style:
                st = Pango.FontDescription.from_string('%s %s' % (fam, self.style))
                fd.set_style(st.get_style()); fd.set_weight(st.get_weight() if not bold else Pango.Weight.BOLD)
            lay.set_font_description(fd); lay.set_text(text, -1)
            lay.set_ellipsize(Pango.EllipsizeMode.NONE)
            cr.move_to(x, y); PangoCairo.show_layout(cr, lay)
            y += lay.get_pixel_size()[1]
        line(self.title_text, 'Tahoma', 16, bold=True)
        y += 6
        try:
            size_kb = (os.path.getsize(self.path) + 1023) // 1024
        except OSError:
            size_kb = 0
        line('Typeface name: %s' % self.family, 'Tahoma', 8)
        line('File size: %d KB' % size_kb, 'Tahoma', 8)
        line(self.version, 'Tahoma', 8)
        y += 4
        cr.set_source_rgb(0, 0, 0); cr.rectangle(10, y, width - 20, 1); cr.fill(); y += 8
        line('abcdefghijklmnopqrstuvwxyz', self.family, 14)
        line('ABCDEFGHIJKLMNOPQRSTUVWXYZ', self.family, 14)
        line('1234567890.:,;(:*!?\')', self.family, 14)
        y += 4
        cr.rectangle(10, y, width - 20, 1); cr.fill(); y += 8
        for s in SIZES:
            top = y
            line('%d' % s, 'Tahoma', 8)
            y = top
            line('The quick brown fox jumps over the lazy dog. 1234567890', self.family, s, x=34)
            y += 2

    def print_sample(self):
        op = Gtk.PrintOperation()
        op.set_n_pages(1)
        op.connect('draw-page', lambda o, ctx, n: self.render(ctx.get_cairo_context(), ctx.get_width()))
        if DRY:
            log('would print font sample', self.path)
            return
        op.run(Gtk.PrintOperationAction.PRINT_DIALOG, self)
