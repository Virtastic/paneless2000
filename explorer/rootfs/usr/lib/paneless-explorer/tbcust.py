"""The Standard Buttons toolbar: which buttons, in which order, with which text and pictures (View > Toolbars > Customize...: comctl32 dialog 200
with browselc's Text options and Icon options 256 below it; the dialog itself is cpl2's tbcustomize.py). Kept in the 'bars' of views.json: buttons, text, icons; nothing there: Windows
2000's own bar. The choice holds for every window at once, as in Windows."""
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
import os  # noqa: E402

import w2kdraw as D  # noqa: E402
from chrome import TbButton, TbSeparator  # noqa: E402

SEP = '-'
DEFAULT = ['back', 'fwd', 'up', SEP, 'search', 'folders', 'history', SEP, 'moveto', 'copyto', 'delete', 'undo', SEP, 'views']
# key: picture, name, text beside it with "Selective text", more for TbButton, what it does (methods of the window)
CATALOGUE = {
    'back': ('back', 'Back', True, {'split': True}, lambda w: w.go_back()),
    'fwd': ('forward', 'Forward', False, {'split': True}, lambda w: w.go_forward()),
    'stop': ('stop', 'Stop', False, {}, None),                   # a folder is there before it could be stopped
    'refresh': ('refresh', 'Refresh', False, {}, lambda w: w.refresh(keep=True)),
    'home': ('home', 'Home', False, {}, lambda w: w._home()),
    'up': ('up', 'Up', False, {}, lambda w: w.go_up()),
    'mapdrive': ('mapdrive', 'Map Drive', False, {}, lambda w: w._map_drive()),
    'disconnect': ('disconnect', 'Disconnect', False, {}, lambda w: w.app.run_cmd(['paneless-cpl2', 'disconnectdrive'])),
    'search': ('search', 'Search', True, {'toggle': True}, lambda w: w.set_search(not w.find_on)),
    'favorites': ('favorites', 'Favorites', True, {'toggle': True}, lambda w: w.set_favorites(not w.fav_on)),
    'folders': ('folders', 'Folders', True, {'toggle': True, 'dx': -1}, lambda w: w.set_folders(not w.folders_on)),
    'history': ('history', 'History', True, {'toggle': True, 'dw': -2}, lambda w: w._history_bar()),
    'full': ('full', 'Full Screen', False, {}, lambda w: w._full_screen()),
    'moveto': ('moveto', 'Move To', False, {}, lambda w: w.move_to()),
    'copyto': ('copyto', 'Copy To', False, {'dw': -1}, lambda w: w.copy_to()),
    'delete': ('delete', 'Delete', False, {}, lambda w: w.delete_selected()),
    'undo': ('undo', 'Undo', False, {}, lambda w: w.ops.do_undo(w)),
    'views': ('views', 'Views', False, {'arrow': True}, None),
    'props': ('props', 'Properties', False, {}, lambda w: w.properties()),
    'cut': ('cut', 'Cut', False, {}, lambda w: w.cut()),
    'copy': ('copy', 'Copy', False, {}, lambda w: w.copy()),
    'paste': ('paste', 'Paste', False, {}, lambda w: w.paste()),
    'options': ('options', 'Folder Options', False, {}, lambda w: w._folder_options()),
}
TEXT, ICONS = ('under', 'right', 'none'), ('small', 'large')


def chosen(bars):
    """(buttons, text, icons), whatever the file says"""
    b = bars.get('buttons')
    b = [k for k in b if k in CATALOGUE or k == SEP] if isinstance(b, list) else list(DEFAULT)
    return b, bars.get('text') if bars.get('text') in TEXT else 'right', bars.get('icons') if bars.get('icons') in ICONS else 'small'


def build(win, box):
    """the buttons go into box behind what is there already -> {key: button}"""
    buttons, text, icons = chosen(win.app.bars)
    import paneless_policy as P                                    # gpedit.msc
    off = {k for k, name in (('search', 'NoShellSearchButton'), ('mapdrive', 'NoNetConnectDisconnect'), ('disconnect', 'NoNetConnectDisconnect'),
                             ('options', 'NoFolderOptions')) if P.on(name)}
    buttons = [k for k in buttons if k not in off]
    out, big, first = {}, icons == 'large', True
    h = TbButton.H + (4 if big else 0) + (13 if text == 'under' else 0)
    for k in buttons:
        if k == SEP:
            s = TbSeparator(8 if first else 7, h)
            first = False
            box.pack_start(s, False, False, 0)
            s.show()
            continue
        if k in out:
            continue
        pic, name, sel, more, act = CATALOGUE[k]
        label = name if text == 'under' or text == 'right' and sel else None
        b = TbButton(pic, label, tip=name, big=big, under=text == 'under', **({x: v for x, v in more.items() if x not in ('dx', 'dw')} if big or text != 'right' else more))
        b.connect('status-text', lambda _b, t: win.status.set_simple(t or None))
        if act:
            b.connect('clicked', lambda _b, f=act: f(win))
        out[k] = b
        box.pack_start(b, False, False, 0)
        b.show()
    return out


def customize(win):
    """changes are seen at once in every window; Close ends the dialog"""
    import pages
    pages.load()
    import tbcustomize
    app = win.app

    def changed(buttons, text, icons):
        app.bars['buttons'] = buttons
        if buttons == DEFAULT:
            app.bars.pop('buttons')
        app.bars['text'], app.bars['icons'] = text, icons
        app.save_bars()
        for w in app.get_windows():
            if hasattr(w, 'rebuild_toolbar'):
                w.rebuild_toolbar()
    tbcustomize.run(win, [(k, v[1], os.path.join(D.RES, 'tb', v[0] + '-hot.png')) for k, v in CATALOGUE.items()], DEFAULT, *chosen(app.bars), changed)
