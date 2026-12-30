# PANELESS Explorer - scraps: text dropped on or pasted into a folder becomes a file "WordPad Document Scrap 'first words...'.shs".
# The name is made as shscrap.dll makes it: up to 16 characters of the text, "_" for what a file name should not have, "()" is where the
# number goes when the name is taken. A scrap holds Rich Text (or the plain text as such) and opens in WordPad, never anything else.
import os
import subprocess
import sys

NAME = "WordPad Document Scrap () '%s...'.shs"                      # shscrap.dll 517 with WordPad's AuxUserType\2
RTF = ('text/rtf', 'application/rtf', 'text/richtext', 'Rich Text Format')
TEXT = ('UTF8_STRING', 'text/plain;charset=utf-8', 'text/plain', 'STRING', 'TEXT')
FILES = ('text/uri-list', 'x-special/gnome-copied-files', 'XFDESKTOP_ICON', 'text/x-moz-url', '_NETSCAPE_URL')
OK = set("!#$%&'()-@^_`{}~")


def words(text):
    """the part of the name that comes from the text"""
    out = ''
    for c in text[:256].lstrip(''.join(map(chr, range(33))))[:16]:
        out += ' ' if c <= ' ' else c if ord(c) >= 0x7f and c.isprintable() or c.isascii() and c.isalnum() or c in OK else '_'
    return out


def path_for(folder, text):
    w = words(text)
    names = [NAME.replace('() ', ''), NAME] if w else ['Scrap.shs', 'Scrap ().shs']                # 516: nothing to read in it
    n = 1
    while True:
        s = names[0] if n == 1 else names[1].replace('()', '(%d)' % n)
        p = os.path.join(folder, s % w if w else s)
        if not os.path.lexists(p):
            return p
        n += 1


def as_rtf(text):
    out = []
    for c in text.replace('\r\n', '\n').replace('\r', '\n').replace('\0', ''):
        o = ord(c)
        if c in '\\{}':
            out.append('\\' + c)
        elif c == '\n':
            out.append('\\par\n')
        elif c == '\t':
            out.append('\\tab ')
        elif o < 128:
            out.append(c)
        else:
            b = c.encode('utf-16-le')
            out += ['\\u%d?' % int.from_bytes(b[i:i + 2], 'little', signed=True) for i in range(0, len(b), 2)]
    return ('{\\rtf1\\ansi\\ansicpg1252\\deff0{\\fonttbl{\\f0\\fswiss Arial;}}\\pard\\f0\\fs20 ' + ''.join(out) + '}').encode('ascii')


def create(folder, text, rtf=None):
    """-> the new file; OSError when it cannot be written"""
    data = rtf.rstrip(b'\0') if rtf and rtf[:5] == b'{\\rtf' else as_rtf(text)
    while True:
        p = path_for(folder, text)
        try:
            with open(p, 'xb') as f:
                f.write(data)
            return p
        except FileExistsError:
            continue


def pick(names):
    """(kind of text, [formats to ask for]) of what a program offers; files and addresses are none"""
    names = set(names)
    if names & set(FILES):
        return []
    text = [n for n in TEXT if n in names][:1]
    return [n for n in RTF if n in names][:1] + text if text else []


# ---- the Clipboard
def available(cb):
    ok, atoms = cb.wait_for_targets()
    return bool(ok and pick(a.name() for a in atoms))


def paste(cb, win, dest):
    """what Paste does when the Clipboard holds text. False: it does not"""
    from gi.repository import Gdk
    ok, atoms = cb.wait_for_targets()
    get = pick(a.name() for a in atoms) if ok else []
    if not get:
        return False
    data = {}
    for n in get:
        sd = cb.wait_for_contents(Gdk.Atom.intern(n, False))
        if sd is not None:
            data[n] = sd
    return take(win, dest, data)


def take(win, dest, data):
    """data: {format: Gtk.SelectionData}"""
    import shellns as ns
    import fileops
    folder = ns.DESKDIR if dest == ns.DESKTOP else ns.path_of(dest) if dest.startswith('file:') else None
    rtf = next((bytes(d.get_data() or b'') for n, d in data.items() if n in RTF), None)
    text = next((d.get_text() or '' for n, d in data.items() if n in TEXT), '')
    if not folder or not (text or rtf):
        return False
    try:
        create(folder, text, rtf)
    except OSError as e:                                             # shscrap.dll 280
        fileops.msgbox(win, 'Problem with Scrap/Document Shortcut', 'Unable to create a scrap/shortcut file %s\n\n%s'
                       % (os.path.basename(path_for(folder, text)), e.strerror), 'dialog-error')
    return True


# ---- dragging: put in front of the handlers for files (dropping.py), it only answers to text
def install(w):
    """w: a DropSide"""
    from gi.repository import Gdk, Gtk
    st = {}

    def want(ctx):
        return pick(a.name() for a in ctx.list_targets())

    def dests(names):
        return Gtk.TargetList.new([Gtk.TargetEntry.new(n, 0, 0) for n in ['text/uri-list'] + list(names)])

    def place(ctx, x, y):
        bx, by = w._dnd_bin(x, y)
        mark, dest = w._dnd_at(bx, by, ctx)
        import shellns as ns
        ok = dest and (dest == ns.DESKTOP or dest.startswith('file:') and ns.path_of(dest))
        return (mark, dest) if ok else (None, None)

    def motion(_w, ctx, x, y, time):
        if not want(ctx):
            return False
        mark, dest = place(ctx, x, y)
        w._dnd_mark(mark)
        Gdk.drag_status(ctx, Gdk.DragAction.COPY if dest else 0, time)
        return True

    def drop(_w, ctx, x, y, time):
        get = want(ctx)
        if not get:
            return False
        _mark, dest = place(ctx, x, y)
        if not dest:
            Gtk.drag_finish(ctx, False, False, time)
            return True
        st.update(ctx=ctx, get=get, dest=dest, data={})
        w.drag_dest_set_target_list(dests(get))                     # GTK only hands over what is in the widget's list
        w.drag_get_data(ctx, Gdk.Atom.intern(get[0], False), time)
        return True

    def received(_w, ctx, _x, _y, sd, _info, time):
        if st.get('ctx') != ctx:
            return
        w.stop_emission_by_name('drag-data-received')
        if sd.get_length() > 0:
            st['data'][st['get'][0]] = sd.copy()
        st['get'].pop(0)
        if st['get']:
            w.drag_get_data(ctx, Gdk.Atom.intern(st['get'][0], False), time)
            return
        dest, data = st['dest'], st['data']
        st.clear()
        w.drag_dest_set_target_list(dests(()))
        Gtk.drag_finish(ctx, bool(data), False, time)
        w._dnd_mark(None)
        if data:
            take(w.get_toplevel(), dest, data)
    w.connect('drag-motion', motion)
    w.connect('drag-drop', drop)
    w.connect('drag-data-received', received)


# ---- paneless-scrap: the desktop's side, and opening
def main(argv):
    if argv[:1] in (['--new'], ['--name']):                                        # paneless-scraps.h: "<bytes of RTF>\n", RTF, text (UTF-8)
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        n = int(sys.stdin.buffer.readline(32))
        rtf, text = sys.stdin.buffer.read(n) if n else None, sys.stdin.buffer.read().decode('utf-8', 'replace')
        if argv[0] == '--name':                                      # only what the file will be called
            print(path_for(argv[1], text))
            return 0
        import gi
        gi.require_version('Gtk', '3.0')
        import fileops
        try:
            create(argv[1], text, rtf)
        except OSError as e:
            fileops.msgbox(None, 'Problem with Scrap/Document Shortcut', 'Unable to create a scrap/shortcut file %s\n\n%s'
                           % (os.path.basename(path_for(argv[1], text)), e.strerror), 'dialog-error')
            return 1
        return 0
    for p in argv:
        try:
            with open(p, 'rb') as f:
                ok = f.read(5) == b'{\\rtf'
            text = 'This is not a valid scrap/document shortcut file.'            # 1024: also those of real Windows (an OLE container)
        except OSError as e:
            ok, text = False, 'Unable to open %s\n\n%s' % (os.path.basename(p), e.strerror)
        if ok:
            os.environ.pop('PYTHONPATH', None)
            subprocess.Popen(['paneless-wordpad', os.path.abspath(p)], start_new_session=True)
            continue
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import gi
        gi.require_version('Gtk', '3.0')
        import fileops
        fileops.msgbox(None, 'Problem with Scrap/Document Shortcut', text, 'dialog-error')
    return 0
