"""Customize This Folder Wizard (ieshwiz.exe, dialogs 302, 303, 304, 307, 308, 310, 311): paneless-cpl2 customize FOLDER

What it changes is in the folder itself (desktop.ini, see folderlook.py). HTML templates are greyed: they are programs that run when a
folder is opened."""
import os
import sys

from cplbase import Gtk, Gdk, GLib, GdkPixbuf, message
from display import ColorButton
from hdwwiz import text, _area, _white
from w2kdlg import DlgPage, Etched, mx
from wizard97 import Wizard, PPage, W, H

sys.path.append('/usr/lib/paneless-explorer')
import folderlook  # noqa: E402

DIRS = ('/usr/share/paneless/wallpapers', '/usr/share/backgrounds')
TASKS = {1026: 'This option allows you to customize one or many of the aspects of the folder\'s appearance.',
         1027: 'This option enables you to set a picture as the background of the icon area, and to set icon caption colors. ',
         1024: 'This option enables you to specify a string that will be used as the comment for this folder.',
         1011: 'This option allows you to remove parts of previous customizations done on this folder and restore it to the default state.'}


def picture(n, w, h):
    img = Gtk.DrawingArea()
    img.set_size_request(w, h)
    pb = GdkPixbuf.Pixbuf.new_from_file('/usr/share/paneless/cpl2/bmp/ieshwiz-%d.png' % n)

    def draw(a, cr):
        Gdk.cairo_set_source_pixbuf(cr, pb, 0, 0)
        cr.get_source().set_filter(0)                      # FILTER_FAST: whole pixels at double size
        cr.paint()
        return True
    img.connect('draw', draw)
    return img


class FolderWizard(Wizard):
    title = 'Customize This Folder Wizard'

    def __init__(self, folder='', *_):
        self.folder = os.path.realpath(folder)
        self.look = folderlook.read(self.folder)
        self.image, self.fg, self.bg = self.look['image'], self.look['text'], self.look['back']
        super().__init__()

    # ---- pages
    def outer(self, name, title):
        p = PPage()
        p.put(_area(W, H, _white), 0, 0)
        p.put(picture(312, 164, 314), 0, 0)
        p.at(text('', 300, markup='<span font_family="PANELESS Verdana 16,Verdana" weight="bold" size="12288">%s</span>' % GLib.markup_escape_text(title)), 174, 12)
        self.stack.add_named(p, name)
        return p

    def inner(self, name, title, sub, dlg, custom=None):
        p = PPage()
        p.put(_area(W, 58, _white), 0, 0)
        p.put(text(title, bold=True), 22, 10)
        p.put(text(sub, 380), 44, 25)
        p.put(picture(313, 49, 49), W - 54, 5)
        e = Etched('horz')
        e.set_size_request(W, 2)
        p.put(e, 0, 58)
        d = DlgPage('ieshwiz', dlg, custom=custom)
        p.put(d, (W - mx(317)) // 2, 68)
        self.stack.add_named(p, name)
        return d

    def pages(self):
        p = self.outer('welcome', 'Welcome to the Customize This Folder Wizard')
        p.at(text('This wizard will help you change the appearance of this folder. The changes you make can be seen by anyone who opens the '
                  'folder.'), 174, 66, 300)
        p.at(text('Click Next to continue or Cancel to exit the Customize This Folder wizard.'), 174, 266, 300)

        d = self.what = self.inner('what', 'Customize This Folder', 'Do you want to customize this folder or remove previous customizations?', '304')
        d.w[1011].join_group(d.w[1026])
        d.w[1026].set_active(True)
        d.sensitive(1028, False)
        d.w[1027].set_active(True)
        l = self.look
        self.had = {'image': bool(l['image']), 'colors': bool(l['text'] or l['back']), 'comment': bool(l['comment'])}
        d.sensitive(1011, any(self.had.values()))
        for i in (1026, 1027, 1024, 1011):
            d.w[i].connect('toggled', self.what_changed)
            d.w[i].connect('focus-in-event', lambda w, _e, i=i: self.what.text(1003, TASKS[i]) and False)
        d.text(1003, TASKS[1026])

        d = self.back_page = self.inner('back', 'Modify Background and Filename Appearance', 'This may help you better see the folder\'s contents.',
                                        '302', {1013: self.make_preview, 1002: lambda c: self.color_button('fg'),
                                                1003: lambda c: self.color_button('bg')})
        tv = d.w[1009]
        st = tv.get_model()
        st.append([None, '(None)', ''])
        seen = set()
        for top in DIRS:
            for root, dirs, files in os.walk(top):
                dirs.sort()
                for f in sorted(files, key=str.lower):
                    stem, ext = os.path.splitext(f)
                    if ext.lower() in folderlook.TYPES and stem not in seen:
                        seen.add(stem)
                        st.append(['image-x-generic', stem, os.path.join(root, f)])
        if self.image:
            st.insert(1, ['image-x-generic', 'Current', self.image])
        tv.get_selection().connect('changed', self.picked)
        tv.get_selection().select_path(1 if self.image else 0)
        d.click(1010, self.browse)

        d = self.comment = self.inner('comment', 'Add folder comment', 'Add a folder comment to help you and everyone else keep track of what is in '
                                      'this folder.', '310', {1023: self.make_edit})
        for w in d.get_children():                         # the comment is shown as it is typed
            if isinstance(w, Gtk.Label) and w.get_text().startswith('Note:'):
                w.set_text('Note:  This comment will be visible in the left pane of the folder view.')

        d = self.remove = self.inner('remove', 'Remove Customizations', 'You can remove specific customizations that you no longer need', '307')
        d.sensitive(1032, False)
        for i, k in ((1029, 'image'), (1030, 'colors'), (1031, 'comment')):
            d.sensitive(i, self.had[k])
            d.w[i].connect('toggled', self.update)

        p = self.outer('finish', 'Completing the Customize This Folder Wizard')
        p.at(text('You have successfully completed the Customize This Folder wizard.  You have chosen the following:'), 174, 66, 300)
        self.done = p.at(text('', 300), 174, 128, 300)
        p.at(text('To complete this wizard, click Finish.'), 174, 278, 300)

    def make_edit(self, _c):
        tv = self.edit = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR, accepts_tab=False)
        tv.get_buffer().set_text(self.look['comment'])
        sw = Gtk.ScrolledWindow(shadow_type=Gtk.ShadowType.IN)
        sw.add(tv)
        return sw

    def make_preview(self, _c):
        a = self.preview = Gtk.DrawingArea()
        a.connect('draw', self.draw_preview)
        return a

    def color_button(self, which):
        b = ColorButton(lambda c: (setattr(self, which, tuple(c)), self.preview.queue_draw()))
        b.set_color(getattr(self, which) or ((0, 0, 0) if which == 'fg' else (255, 255, 255)))
        return b

    def draw_preview(self, a, cr):
        w, h = a.get_allocated_width(), a.get_allocated_height()
        cr.set_source_rgb(1, 1, 1)
        cr.paint()
        s = folderlook.surface(self.image) if self.image else None
        if s is not None:
            cr.save()
            cr.rectangle(0, 0, w, h)
            cr.clip()
            cr.scale(0.25, 0.25)
            cr.set_source_surface(s, 0, 0)
            cr.get_source().set_extend(1)                  # EXTEND_REPEAT
            cr.paint()
            cr.restore()
        lo = a.create_pango_layout('Filename')
        tw, th = lo.get_pixel_size()
        x, y = (w - tw) // 2, h // 2
        if self.bg:
            cr.set_source_rgb(*[v / 255 for v in self.bg])
            cr.rectangle(x - 2, y - 1, tw + 4, th + 2)
            cr.fill()
        cr.set_source_rgb(*[v / 255 for v in self.fg or (0, 0, 0)])
        cr.move_to(x, y)
        from gi.repository import PangoCairo
        PangoCairo.show_layout(cr, lo)
        for i, c in enumerate(((0.5, 0.5, 0.5), (1, 1, 1))):
            cr.set_line_width(1)
            cr.set_source_rgb(*c)
            cr.rectangle(0.5 if i == 0 else -1, 0.5 if i == 0 else -1, w if i == 0 else w + 0.5, h if i == 0 else h + 0.5)
            cr.stroke()
        return True

    # ---- answers
    def what_changed(self, *_):
        on = self.what.w[1026].get_active()
        for i in (1027, 1024):
            self.what.sensitive(i, on)
        self.update()

    def picked(self, sel):
        m, it = sel.get_selected()
        if it:
            self.image = m[it][2]
            self.preview.queue_draw()

    def browse(self):
        d = Gtk.FileChooserDialog(title='Browse', transient_for=self, action=Gtk.FileChooserAction.OPEN)
        d.add_buttons('Cancel', Gtk.ResponseType.CANCEL, '_Open', Gtk.ResponseType.ACCEPT)
        f = Gtk.FileFilter()
        f.set_name('Background Files')
        for t in folderlook.TYPES:
            f.add_pattern('*' + t)
            f.add_pattern('*' + t.upper())
        d.add_filter(f)
        p = d.get_filename() if d.run() == Gtk.ResponseType.ACCEPT else None
        d.destroy()
        if p:
            if os.path.getsize(p) > folderlook.MAX_FILE or folderlook.surface(p) is None:
                message(self, 'The file could not be opened because of this error:\n\nThe picture is too large, or it is not a picture.',
                        Gtk.MessageType.ERROR, self.title)
                return
            tv = self.back_page.w[1009]
            it = tv.get_model().append(['image-x-generic', os.path.splitext(os.path.basename(p))[0], p])
            tv.get_selection().select_iter(it)
            tv.scroll_to_cell(tv.get_model().get_path(it), None, False, 0, 0)

    def comment_text(self):
        b = self.edit.get_buffer()
        return b.get_text(b.get_start_iter(), b.get_end_iter(), False).strip()

    def ready(self, name):
        if name == 'what':
            return self.what.w[1011].get_active() or self.what.w[1027].get_active() or self.what.w[1024].get_active()
        if name == 'remove':
            return any(self.remove.w[i].get_active() for i in (1029, 1030, 1031))
        return True

    def next_page(self, name):
        cust, pic, com = (self.what.w[i].get_active() for i in (1026, 1027, 1024))
        if name == 'welcome':
            return 'what'
        if name == 'what':
            return 'remove' if not cust else 'back' if pic else 'comment'
        if name == 'back' and com:
            return 'comment'
        if name == 'finish':
            return self.finish(cust, pic, com)
        self.done.set_text('\n'.join(('Background picture and filename appearance',) * pic + ('Folder comment',) * com if cust else [
            t for i, t in ((1029, 'Remove background picture'), (1030, 'Restore filename appearance'), (1031, 'Remove folder comment'))
            if self.remove.w[i].get_active()]))
        return 'finish'

    def finish(self, cust, pic, com):
        change = {}
        if cust:
            if pic:
                change.update(image=self.image, text=self.fg, back=self.bg)
            if com:
                change['comment'] = self.comment_text()
        else:
            on = [self.remove.w[i].get_active() for i in (1029, 1030, 1031)]
            if on[0]:
                change['image'] = ''
            if on[1]:
                change.update(text=None, back=None)
            if on[2]:
                change['comment'] = ''
        try:
            folderlook.write(self.folder, **change)
        except OSError:
            message(self, 'The wizard cannot customize this folder.  One of the customization files is not accessible.', Gtk.MessageType.ERROR, self.title)
            return None
        self.destroy()
        return None
