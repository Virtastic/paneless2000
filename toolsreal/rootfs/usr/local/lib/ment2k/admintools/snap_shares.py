"""Shared Folders (filemgmt.dll): what Samba really shares. Without Samba the page says so instead of showing an
empty list, as Windows 2000 does when the Server service is not there."""
import json
import shutil
import subprocess
import time

import mmc
import w2kui

TITLE = 'Shared Folders'
HELP = (TITLE + '\n\nFolders that this computer shares on the network, the users who are connected and the files they have open. '
        'Samba does the sharing.')
NONE = ('File and Printer Sharing for Microsoft Networks is not installed on this computer, so it shares no folders and nobody can '
        'connect to it.')


def _out(argv, seconds=8):
    try:
        return subprocess.run(argv, capture_output=True, text=True, timeout=seconds, stdin=subprocess.DEVNULL).stdout
    except (OSError, subprocess.SubprocessError):
        return ''


def usershares():
    rows, cur = [], {}
    for line in _out(['net', 'usershare', 'info', '--long']).splitlines() + ['']:
        line = line.strip()
        if line.startswith('[') and line.endswith(']'):
            cur = {'name': line[1:-1]}
        elif '=' in line and cur:
            k, _, v = line.partition('=')
            cur[k] = v
        elif not line and cur.get('name'):
            rows.append(cur)
            cur = {}
    return rows


def status():
    """smbstatus as a dictionary; {} when this user may not read it."""
    try:
        d = json.loads(_out(['smbstatus', '--json']) or '{}')
    except ValueError:
        return {}
    return d if isinstance(d, dict) else {}


def _vals(d, k):
    v = d.get(k)
    return list(v.values()) if isinstance(v, dict) else []


def since(t):
    try:
        s = int(time.time() - time.mktime(time.strptime(str(t)[:19], '%Y-%m-%dT%H:%M:%S')))
    except ValueError:
        return ''
    return '%02d:%02d:%02d' % (s // 3600, s % 3600 // 60, s % 60) if s >= 0 else ''


class SharesView(mmc.ListView):
    can_refresh = True

    def __init__(self, win, node):
        super().__init__(win, node, [('Shared Folder', 110), ('Shared Path', 200), ('Type', 70), ('# Client Redirections', 120), ('Comment', 150)])
        self.refresh()

    def refresh(self):
        use = [str(t.get('service', '')).lower() for t in _vals(status(), 'tcons')]
        self.set_rows([('shares', [s['name'], s.get('path', ''), 'Windows', str(use.count(s['name'].lower())), s.get('comment', '')], s)
                       for s in usershares()])
        if self.win.view is self:                        # not while the page is being made
            self.win.update_ui()

    def actions(self):
        return [('S_top Sharing', self.stop, self.selected() is not None)]

    def stop(self):
        n = self.selected()['name']
        if w2kui.msgbox(self.win, 'Are you sure you wish to stop sharing %s?' % n, TITLE, 'warning', ('_Yes', '_No'), 1) == 0:
            r = subprocess.run(['net', 'usershare', 'delete', n], capture_output=True, text=True, stdin=subprocess.DEVNULL)
            if r.returncode:
                w2kui.msgbox(self.win, (r.stderr or r.stdout).strip() or 'The share could not be removed.', TITLE, 'error')
            self.refresh()


class SessionsView(mmc.ListView):
    can_refresh = True

    def __init__(self, win, node):
        super().__init__(win, node, [('User', 100), ('Computer', 120), ('Type', 70), ('Open Files', 70), ('Connected Time', 100), ('Idle Time', 80),
                                     ('Guest', 50)])
        self.refresh()

    def refresh(self):
        d = status()
        files = [o.get('server_id', {}).get('pid') for f in _vals(d, 'open_files') for o in _vals(f, 'opens')]
        self.set_rows([('user', [str(s.get('username', '')), str(s.get('remote_machine', '')), 'Windows',
                                 str(files.count(s.get('server_id', {}).get('pid'))), since(s.get('creation_time')), '',
                                 'Yes' if s.get('username') == 'nobody' else 'No'], s) for s in _vals(d, 'sessions')])
        if self.win.view is self:                        # not while the page is being made
            self.win.update_ui()


class FilesView(mmc.ListView):
    can_refresh = True

    def __init__(self, win, node):
        super().__init__(win, node, [('Open File', 260), ('Accessed By', 100), ('Type', 70), ('# Locks', 60), ('Open Mode', 90)])
        self.refresh()

    def refresh(self):
        rows = []
        for f in _vals(status(), 'open_files'):
            for o in _vals(f, 'opens'):
                mode = o.get('access_mask', {}).get('text', '') if isinstance(o.get('access_mask'), dict) else ''
                rows.append(('file', ['%s/%s' % (f.get('service_path', ''), f.get('filename', '')), str(o.get('username', o.get('uid', ''))), 'Windows',
                                      str(f.get('num_pending_deletes', 0)), 'Write+Read' if 'W' in mode else 'Read'], f))
        self.set_rows(rows)
        if self.win.view is self:                        # not while the page is being made
            self.win.update_ui()


def make_node():
    def view(cls):
        return lambda w, n: cls(w, n) if shutil.which('net') and shutil.which('smbd', path='/usr/sbin:/usr/bin') else mmc.MessageView(w, n, NONE)
    return mmc.Node(TITLE, 'shares', help_text=HELP, children=[
        mmc.Node(t, 'folder', view=view(c), children=[], help_text=HELP) for t, c in
        (('Shares', SharesView), ('Sessions', SessionsView), ('Open Files', FilesView))])
