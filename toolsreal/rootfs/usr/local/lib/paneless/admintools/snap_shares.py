"""Shared Folders (filemgmt.dll): the folders this computer shares, who is connected and which files are open.

The shares come from the list that everybody may read. Sessions and open files belong to Samba, which tells them to an
administrator only: the page asks for the password once, and again for Refresh. Without Samba the page says so instead of
showing an empty list, as Windows 2000 does when the Server service is not there."""
import json
import subprocess
import sys
import threading
import time

from gi.repository import GLib

import mmc
import w2kui

sys.path.append('/usr/lib/paneless/cpl2')
import sharing  # noqa: E402

TITLE = 'Shared Folders'
HELP = (TITLE + '\n\nFolders that this computer shares on the network, the users who are connected and the files they have open.')
NONE = ('File and Printer Sharing for Microsoft Networks is not installed on this computer, so it shares no folders and nobody can '
        'connect to it.')


class Status:
    """what the service says; asked once for both pages"""
    data = None

    @classmethod
    def ask(cls, win):
        rc, out = sharing.helper([{'do': 'status'}])
        if rc == 0:
            try:
                cls.data = json.loads(out)
            except ValueError:
                cls.data = {}
        elif rc not in (126, 127):
            w2kui.msgbox(win, out or 'The service did not answer.', TITLE, 'error')
        return cls.data or {}


def _vals(d, k):
    v = d.get(k)
    return list(v.values()) if isinstance(v, dict) else []


def pid(x):
    return str((x.get('server_id') or {}).get('pid', ''))


def since(t):
    try:
        s = int(time.time() - GLib.DateTime.new_from_iso8601(str(t), None).to_unix())
    except (AttributeError, TypeError, GLib.Error):
        return ''
    return '%02d:%02d:%02d' % (s // 3600, s % 3600 // 60, s % 60) if s >= 0 else ''


class SharesView(mmc.ListView):
    can_refresh = True

    def __init__(self, win, node):
        super().__init__(win, node, [('Shared Folder', 110), ('Shared Path', 200), ('Type', 70), ('# Client Redirections', 120), ('Comment', 150)])
        self.refresh()

    def refresh(self):
        use = [str(t.get('service', '')).lower() for t in _vals(Status.data or {}, 'tcons')]
        self.set_rows([('shares', [s['name'], sharing.shown_path(s['path']), 'Windows', str(use.count(s['name'].lower())), s['comment']], s)
                       for s in sharing.load()['shares']])
        if self.win.view is self:                        # not while the page is being made
            self.win.update_ui()

    def actions(self):
        if self.selected() is None:
            return [('New File _Share...', self.new, True)]
        return [('_Stop Sharing', self.stop, True), ('P_roperties', self.properties, True)]

    def activate(self, *_):
        self.properties()

    def open(self, path):
        """the Sharing page in a window of its own; the list is read again when it closes"""
        def wait(p):
            p.wait()
            GLib.idle_add(lambda: self.refresh() and False)
        threading.Thread(target=wait, args=(subprocess.Popen(['paneless-cpl2', 'sharing', path]),), daemon=True).start()

    def new(self):
        from gi.repository import Gtk
        d = Gtk.FileChooserNative(title='Create Shared Folder', transient_for=self.win, action=Gtk.FileChooserAction.SELECT_FOLDER)
        path = d.get_filename() if d.run() == Gtk.ResponseType.ACCEPT else None
        d.destroy()
        if path:
            self.open(path)

    def properties(self):
        if self.selected() is not None:
            self.open(self.selected()['path'])

    def stop(self):
        n = self.selected()['name']
        if w2kui.msgbox(self.win, 'Are you sure you wish to stop sharing %s?' % n, TITLE, 'warning', ('_Yes', '_No'), 1) == 0:
            rc, text = sharing.helper([{'do': 'share-delete', 'name': n}])
            if rc and rc != 126:
                w2kui.msgbox(self.win, text or 'Access is denied.', TITLE, 'error')
            self.refresh()


class _Asked(mmc.ListView):
    can_refresh = True

    def __init__(self, win, node, columns):
        super().__init__(win, node, columns)
        self.fill(Status.data or {})
        if Status.data is None and sharing.load()['shares']:         # nobody can be connected while nothing is shared
            GLib.idle_add(lambda: self.refresh() and False)

    def refresh(self):
        if sharing.load()['shares']:
            self.fill(Status.ask(self.win))
        else:
            self.fill({})

    def put(self, rows):
        self.set_rows(rows)
        if self.win.view is self:                        # not while the page is being made
            self.win.update_ui()


class SessionsView(_Asked):
    def __init__(self, win, node):
        super().__init__(win, node, [('User', 100), ('Computer', 120), ('Type', 70), ('Open Files', 70), ('Connected Time', 100), ('Guest', 50)])

    def fill(self, d):
        files = [pid(o) for f in _vals(d, 'open_files') for o in _vals(f, 'opens')]
        at = {pid(t): t.get('connected_at') for t in _vals(d, 'tcons')}
        self.put([('user', [str(s.get('username', '')), str(s.get('remote_machine', '')), 'Windows', str(files.count(pid(s))), since(at.get(pid(s))), 'No'], s)
                   for s in _vals(d, 'sessions')])

    def actions(self):
        return [('Close _Session', self.close, self.selected() is not None)]

    def close(self):
        if w2kui.msgbox(self.win, 'Are you sure you wish to close this session?', TITLE, 'warning', ('_Yes', '_No'), 1) == 0:
            rc, text = sharing.helper([{'do': 'close', 'pid': int(pid(self.selected()) or 0)}])
            if rc and rc != 126:
                w2kui.msgbox(self.win, text or 'Access is denied.', TITLE, 'error')
            elif rc == 0:
                gone = pid(self.selected())
                for k in ('sessions', 'tcons'):
                    Status.data[k] = {n: x for n, x in (Status.data.get(k) or {}).items() if pid(x) != gone}
                self.fill(Status.data)


class FilesView(_Asked):
    def __init__(self, win, node):
        super().__init__(win, node, [('Open File', 260), ('Accessed By', 100), ('Type', 70), ('Open Mode', 90)])

    def fill(self, d):
        who = {pid(s): str(s.get('username', '')) for s in _vals(d, 'sessions')}
        rows = []
        for f in _vals(d, 'open_files'):
            for o in _vals(f, 'opens'):
                mode = (o.get('access_mask') or {}).get('WRITE_DATA') if isinstance(o.get('access_mask'), dict) else False
                rows.append(('file', [sharing.shown_path('%s/%s' % (f.get('service_path', ''), f.get('filename', ''))), who.get(pid(o), ''), 'Windows',
                                      'Write+Read' if mode else 'Read'], f))
        self.put(rows)


class RootView(mmc.ChildrenView):
    def actions(self):
        items = super().actions()
        if self.win.on_line():
            return items
        import sendmsg
        return [('All Tas_ks', [sendmsg.item(self.win, sendmsg.connected)], True)] + items


def make_node():
    def view(cls):
        return lambda w, n: cls(w, n) if sharing.installed() else mmc.MessageView(w, n, NONE)
    return mmc.Node(TITLE, 'shares', view=RootView, help_text=HELP, children=[
        mmc.Node(t, 'folder', view=view(c), children=[], help_text=HELP) for t, c in
        (('Shares', SharesView), ('Sessions', SessionsView), ('Open Files', FilesView))])
