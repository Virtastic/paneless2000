"""Removable Storage (ntmsmgr.msc, ntmsoprq.msc; ntmsmgr.dll): the drives of this computer whose media can be changed, and what lies in them.

The original keeps libraries, drives, media and media pools for tape and disc changers.  Here every optical drive and every other drive with
removable media is a "stand-alone drive library"; UDisks says what is there, ejects it and connects its file system.  Discs that can be read are in
the Import pool, blank or unknown ones in Unrecognized; no program of this computer keeps a pool of its own, so nothing is ever in Free, and
the commands for that are grey.  The Work Queue holds what was asked for in this session."""
import json
import os
import time

import gi

gi.require_version('Gtk', '3.0')
from gi.repository import Gio, GLib  # noqa: E402

import mmc  # noqa: E402
import tpl  # noqa: E402
import w2kdlg  # noqa: E402
import w2kui  # noqa: E402

TITLE = 'Removable Storage'
HELP = TITLE + '\n\nCatalogs removable media and manages the drives that hold them.'
UD = 'org.freedesktop.UDisks2'
QUEUE = os.path.join(GLib.get_user_runtime_dir(), 'paneless-removable.json')


def S(n):
    return w2kdlg.strings('ntmsmgr')[n]


def text(ay):
    return bytes(ay).rstrip(b'\0').decode('utf-8', 'replace')


def number(path, name):
    try:
        with open(os.path.join(path, name), encoding='ascii', errors='replace') as f:
            return f.read().strip()
    except OSError:
        return ''


class Drive:
    """one drive: `id` its serial name, `block` UDisks' object of what is in it"""

    def __init__(self, path, d, block, b, fs):
        self.path, self.block, self.fs = path, block, fs is not None
        self.vendor, self.model, self.serial, self.revision = d['Vendor'].strip(), d['Model'].strip(), d['Serial'].strip(), d['Revision'].strip()
        self.optical = any('optical' in c for c in d['MediaCompatibility'])
        self.can_eject, self.full, self.blank = d['Ejectable'], d['MediaAvailable'], d['OpticalBlank']
        self.changed = d['TimeMediaDetected'] // 1000000
        self.dev = text(b['Device'])
        self.size, self.label, self.kind = b['Size'], b['IdLabel'], b['IdType']
        self.uuid = b['IdUUID']
        self.points = [text(p) for p in fs['MountPoints']] if fs else []
        self.media_type = S(144) if self.optical else S(145)
        self.name = ' '.join(x for x in (self.vendor, self.model) if x) or S(565)

    @property
    def medium(self):
        """the name of what is in it, None if it is empty"""
        if not self.full:
            return None
        return self.label or (S(174) + ' ' + self.media_type if self.blank or not self.kind else self.media_type)

    @property
    def pool(self):
        return 'Import' if self.kind and not self.blank else 'Unrecognized'

    @property
    def state(self):
        return S(176) if not self.full else S(149) if self.points else S(147)

    def address(self):
        """port, bus, target, LUN, as the kernel numbers it"""
        p = os.path.realpath('/sys/class/block/%s/device' % os.path.basename(self.dev))
        n = os.path.basename(p).split(':')
        return n if len(n) == 4 and all(x.isdigit() for x in n) else ['', '', '', '']


def bus():
    return Gio.bus_get_sync(Gio.BusType.SYSTEM, None)


def drives():
    try:
        objs = bus().call_sync(UD, '/org/freedesktop/UDisks2', 'org.freedesktop.DBus.ObjectManager', 'GetManagedObjects', None, None,
                               Gio.DBusCallFlags.NONE, 5000, None).unpack()[0]
    except GLib.Error:
        return []
    out = []
    for path, ifs in objs.items():
        d = ifs.get(UD + '.Drive')
        if not d or not d['MediaRemovable'] or any('floppy' in c for c in d['MediaCompatibility']):
            continue
        mine = {p: i for p, i in objs.items() if i.get(UD + '.Block', {}).get('Drive') == path}
        whole = next((p for p, i in mine.items() if UD + '.Partition' not in i), None)
        if whole is None:
            continue
        got = whole
        if UD + '.PartitionTable' in mine[whole]:                              # the first partition with files on it stands for the medium
            got = next((p for p in sorted(mine) if UD + '.Filesystem' in mine[p]), whole)
        out.append(Drive(path, d, got, mine[got][UD + '.Block'], mine[got].get(UD + '.Filesystem')))
    return sorted(out, key=lambda x: x.dev)


# ------------------------------------------------------------------------------------------------------------------ the work queue
def queue():
    try:
        with open(QUEUE, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def note(item):
    q = [x for x in queue() if x['id'] != item['id']][-99:] + [item]
    try:
        with open(QUEUE + '.new', 'w', encoding='utf-8') as f:
            json.dump(q, f)
        os.replace(QUEUE + '.new', QUEUE)
    except OSError:
        pass


def when(t):
    if not t:
        return ''
    x = time.localtime(t)
    return '%d/%d/%d %d:%02d %s' % (x.tm_mon, x.tm_mday, x.tm_year, x.tm_hour % 12 or 12, x.tm_min, 'AM' if x.tm_hour < 12 else 'PM')


def work(win, drive, what, done):
    """what: 593 eject, 595 inventory, 596 mount, 591 dismount. It is written into the queue, done beside the window and answered"""
    item = {'id': '%d.%d' % (time.time_ns(), os.getpid()), 'what': what, 'state': 129, 'queued': time.time(), 'done': 0, 'media': drive.medium or '',
            'device': drive.name, 'error': ''}
    note(item)

    def call(obj, iface, method, *args):
        bus().call_sync(UD, obj, UD + '.' + iface, method, GLib.Variant(*args) if args else GLib.Variant('(a{sv})', ({},)), None,
                        Gio.DBusCallFlags.ALLOW_INTERACTIVE_AUTHORIZATION, 60000, None)

    def run():
        if what in (593, 591) and drive.points:
            call(drive.block, 'Filesystem', 'Unmount')
        if what == 593:
            call(drive.path, 'Drive', 'Eject')
        elif what == 595:
            call(drive.block, 'Block', 'Rescan')
        elif what == 596:
            call(drive.block, 'Filesystem', 'Mount')
        return True

    def over(r):
        item['done'] = time.time()
        item['state'] = 130
        if isinstance(r, Exception):
            item['state'] = 131
            raw = getattr(r, 'message', str(r))
            if 'DeviceBusy' in raw or 'busy' in raw:
                item['error'] = 'The requested resource is in use.'
            elif 'NotAuthorized' in raw or 'Dismissed' in raw:
                item['error'] = '' if 'Dismissed' in raw else 'Access is denied.'
                item['state'] = 138 if 'Dismissed' in raw else 131
            else:
                item['error'] = 'The device is not ready.'
                print(raw)
        note(item)
        done()
        if item['error']:
            w2kui.msgbox(win, item['error'], TITLE, 'error')
    w2kui.bg(run, over)


# ------------------------------------------------------------------------------------------------------------------ pages
def sheet(win, title, pages):
    from cplbase import cpl
    s = cpl.Sheet(title, 'paneless-removable', parent=win, apply_cb=lambda: True)
    for p in pages:
        w2kdlg.add_page(s, p)
    w2kdlg.fit_sheet(s)
    s.show_all()
    s.present()


def page(name, grey=(), checked=(), **texts):
    p = tpl.DlgPage('ntmsmgr', 'IDD_' + name)
    for k, v in texts.items():
        p.text(int(k[1:]), v)
    for c in checked:
        p.check(c, True)
    for c in grey:
        p.sensitive(c, False)
    return p


def device(d, name, texts):
    """Device Information of a drive or a library: ids of maker, model, serial number, revision, port, bus, target, LUN"""
    return page(name, **dict(zip(('i%d' % i for i in texts), [d.vendor or S(566), d.model or S(565), d.serial, d.revision] + d.address())))


def drive_properties(win, d):
    g = page('DRGENPAGE', grey=(1103, 1115, 1117, 1107), checked=(1107,), i1105=d.dev and shown(d), i1103=d.name,
             i1119=S(550) if d.full else S(549), i1110=d.medium or '', i1122=d.media_type if d.full else '', i1112='', i1108='')
    sheet(win, d.name + ' Properties', [g, device(d, 'DRDEVPAGE', (1124, 1139, 1137, 1135, 1131, 1126, 1133, 1129))])


def library_properties(win, d):
    g = page('LUGENPAGE', grey=(1210, 1186, 1189, 1185, 1188), checked=(1188,), i1210=d.name, i1212=S(123))
    g.combo(1189, [S(530)], 0)
    c = page('LUCOMPPAGE', grey=(1030, 1032, 1038, 1040), i1028=S(533), i1036=S(540), i1034=S(523), i1027=S(518))
    m = page('LUMEDPAGE', grey=(1207, 1209), i1198=S(527) if d.full else S(526), i1202=S(513))
    tpl.listbox(m, 1209, [d.media_type])
    dev = device(d, 'LUDEVINFOPAGE', (1082, 1099, 1097, 1095, 1089, 1084, 1091, 1087))
    dev.text(1101, S(22))
    dev.text(1093, shown(d))
    sheet(win, d.name + ' Properties', [g, c, m, dev])


def media_properties(win, d):
    g = page('PMGENPAGE', grey=(1265, 1274), checked=(1265,), i1274=d.medium, i1278=d.state, i1280=d.media_type, i1276=d.uuid, i1263='',
             i1272=d.pool + '\\' + d.media_type, i1269=S(574), i1268=d.name, i1271=S(568), i1270=shown(d))
    side = page('SDGENPAGE', grey=(1313, 1306), i1313=d.medium, i1306='', i1320=d.state, i1315=S(140).replace('%1!u!', '1'),
                i1311={'iso9660': 'CDFS', 'udf': 'UDF', 'vfat': 'FAT32', 'ntfs': 'NTFS'}.get(d.kind, d.kind), i1309=d.label, i1319='', i1317='')
    sheet(win, d.medium + ' Properties', [g, side])


def pool_properties(win, node):
    leaf = isinstance(node, Pool) and node.kind
    here = [d for d in drives() if d.full and d.pool == node.top and d.media_type == node.kind] if leaf else []
    g = page('MPGENPAGE', grey=(1236, 1227, 1231, 1234, 1232, 1220, 1226, 1222, 1223, 1224), i1236=node.title,
             i1238=S({'Free': 624, 'Import': 626}.get(node.top, 625)),
             i1229=(S(609) if len(here) == 1 else S(610)).replace('%1!d!', str(len(here))).replace('%2!d!', '0') if leaf else
             S(611).replace('%1!d!', str(len(node.children()))))
    if leaf:
        g.check(1234, True)
        g.combo(1232, [node.kind], 0)
    else:
        g.check(1231, True)
    sheet(win, node.title + ' Properties', [g])


def root_properties(win):
    q = queue()
    busy, wait = sum(x['state'] == 129 for x in q), 0
    g = page('ROOTPAGE', grey=(1295, 1303), i1304=S(849).replace('%1!d!', str(busy)).replace('%2!d!', str(wait)), i1298=S(849).replace('%1!d!', '0').replace('%2!d!', '0'))
    sheet(win, TITLE + ' Properties', [g])


def item_properties(win, x):
    p = page('LRGENPAGE', i1183=GLib.get_user_name(), i1165=os.uname().nodename.split('.')[0].upper(), i1163=TITLE, i1169=S(x['what']), i1176=S(x['state']),
             i1181=when(x['queued']), i1179=when(x['done']), i1174=x['media'], i1171=x['device'])
    if x['error']:
        for c in (1168, 1167):
            p.w[c].set_no_show_all(False)
            p.w[c].show()
        p.text(1167, x['error'])
    sheet(win, S(649), [p])


def shown(d):
    """the drive as Explorer names it"""
    import sys
    if '/usr/lib/paneless-explorer' not in sys.path:
        sys.path.append('/usr/lib/paneless-explorer')
    try:
        import shellns
        for x in shellns.DRIVES.list():
            if d.dev in [str(v) for v in x]:
                return x[0][:1] + ':'
    except Exception:                                                           # noqa: BLE001: then the device itself
        pass
    return '\\\\.\\CDROM%s' % d.dev[-1] if d.optical else d.dev.replace('/dev/', '\\\\.\\')


# ------------------------------------------------------------------------------------------------------------------ views
class Live(mmc.ListView):
    """a list that follows the drives by itself"""
    can_refresh = True

    subs = ()

    def __init__(self, win, node, columns):
        super().__init__(win, node, columns)
        c, self.wait = bus(), 0
        self.subs = [(c, c.signal_subscribe(UD, i, m, None, None, Gio.DBusSignalFlags.NONE, self.later)) for i, m in (
            ('org.freedesktop.DBus.Properties', 'PropertiesChanged'), ('org.freedesktop.DBus.ObjectManager', 'InterfacesAdded'),
            ('org.freedesktop.DBus.ObjectManager', 'InterfacesRemoved'))]
        self.refresh()

    def later(self, *_):
        if not self.wait:
            self.wait = GLib.timeout_add(400, self.now)

    def now(self):
        self.wait = 0
        if self.subs:
            self.refresh()
        return False

    def destroy(self):
        for c, s in self.subs:
            c.signal_unsubscribe(s)
        self.subs = []
        super().destroy()

    def refresh(self):
        old = self.selected()
        rows = self.rows()
        self.set_rows(rows)
        for r in self.store:
            if old is not None and self.same(r[len(self.columns) + 1], old):
                self.select(r)
        if self.win.view is self:
            self.win.update_ui()

    def selected(self):
        return super().selected() if self.subs else None                        # a list that is being closed has no selection any more

    @staticmethod
    def same(a, b):
        return getattr(a, 'path', a) == getattr(b, 'path', b)

    def has_properties(self):
        return True

    def can_properties(self):
        return self.selected() is not None


class DriveView(Live):
    """Physical Locations, Drives and Media: the same drives, seen three ways"""

    def drive(self):
        return self.selected()

    def do(self, what):
        d = self.drive()
        if d is not None:
            work(self.win.top if hasattr(self.win, 'top') else self.win, d, what, lambda: self.subs and self.refresh())


class PlacesView(DriveView):
    def __init__(self, win, node):
        super().__init__(win, node, [(S(32), 220), (S(38), 130), (S(37), 90)])

    def rows(self):
        self.node.follow(self.win)
        return [('ntms-library', [d.name, S(22), S(123)], d) for d in drives()]

    def actions(self):
        d = self.drive()
        return [('_Eject', lambda: self.do(593), bool(d and d.full and d.can_eject)), ('In_ventory', lambda: self.do(595), bool(d))]

    def properties(self):
        library_properties(self.win, self.drive())

    def activate(self, d):
        n = next((c for c in self.node.children() if c.drive.path == d.path), None)
        if n is not None:
            self.win.select_node(n)


class DrivesView(DriveView):
    def __init__(self, win, node):
        super().__init__(win, node, [(S(32), 200), (S(37), 90), (S(72), 130), (S(71), 90)])

    def rows(self):
        return [('ntms-drive', [d.name, d.state, d.medium or '', d.media_type], d) for d in drives() if d.path == self.node.parent.drive.path]

    def actions(self):
        d = self.drive()
        return [('Di_smount', lambda: self.do(591), bool(d and d.points)), ('_Clean', lambda: None, False), ('Mark as _Clean', lambda: None, False)]

    def properties(self):
        drive_properties(self.win, self.drive())


class MediaView(DriveView):
    def __init__(self, win, node):
        super().__init__(win, node, [(S(32), 150), (S(38), 80), (S(48), 150), (S(37), 80), (S(54), 170)])

    def mine(self, d):
        return d.path == self.node.parent.drive.path

    def rows(self):
        return [('ntms-media', [d.medium, d.media_type, d.pool + '\\' + d.media_type, d.state, d.name], d) for d in drives() if d.full and self.mine(d)]

    def actions(self):
        d = self.drive()
        return [('_Eject', lambda: self.do(593), bool(d and d.can_eject)), mmc.SEP, ('_Mount', lambda: self.do(596), bool(d and d.fs and not d.points)),
                ('Di_smount', lambda: self.do(591), bool(d and d.points)), mmc.SEP, ('_Prepare', lambda: None, False), ('_Deallocate', lambda: None, False)]

    def properties(self):
        media_properties(self.win, self.drive())


class PoolMedia(MediaView):
    def mine(self, d):
        return d.pool == self.node.top and d.media_type == self.node.kind

    def scope_properties(self):
        pool_properties(self.win, self.node)


class PoolsView(mmc.ChildrenView):
    def __init__(self, win, node):
        super().__init__(win, node, [(S(32), 180), (S(38), 150)])

    def row_values(self, c):
        return [c.title, S({'Free': 624, 'Import': 626}.get(c.top, 625))]

    def actions(self):
        return [('Create _Media Pool...', lambda: None, False)] + super().actions()

    def has_properties(self):
        return True

    def can_properties(self):
        return self.tv.get_selection() is not None and self.selected() is not None      # None: the list is being closed

    def properties(self):
        pool_properties(self.win, self.selected())

    def scope_properties(self):
        if isinstance(self.node, Pool):
            pool_properties(self.win, self.node)


class QueueView(Live):
    def __init__(self, win, node):
        super().__init__(win, node, [(S(82), 130), (S(37), 80), (S(80), 120), (S(81), 120), (S(24), 100), (S(66), 150)])

    @staticmethod
    def same(a, b):
        return a['id'] == b['id']

    def rows(self):
        return [('ntms-queue', [S(x['what']), S(x['state']), when(x['queued']), when(x['done']), x['media'], x['device']], x) for x in reversed(queue())]

    def actions(self):
        return [('_Cancel Request', lambda: None, False), ('Re-order _Mounts...', lambda: None, False)]

    def properties(self):
        item_properties(self.win, self.selected())


class RequestsView(mmc.ListView):
    """What a program wants a person to do with a disc that is not in a drive: no program of this computer asks that way, so the list is empty"""
    can_refresh = True

    def __init__(self, win, node):
        super().__init__(win, node, [(S(97), 220), (S(37), 80), (S(34), 110), (S(96), 120)])

    def actions(self):
        return [('_Complete', lambda: None, False), ('Re_fuse', lambda: None, False)]


class RootView(mmc.ChildrenView):
    def has_properties(self):
        return True

    def can_properties(self):
        return True

    def scope_properties(self):
        root_properties(self.win)

    def properties(self):
        root_properties(self.win)


# ------------------------------------------------------------------------------------------------------------------ nodes
class Pool(mmc.Node):
    def __init__(self, title, top, kind=None, children=()):
        super().__init__(title, 'ntms-pool', children=list(children), view=PoolMedia if kind else PoolsView, help_text=HELP)
        self.top, self.kind = top, kind


class Library(mmc.Node):
    def __init__(self, d):
        self.drive = d
        super().__init__(d.name, 'ntms-library', view=LibraryView, help_text=HELP, children=[
            mmc.Node(S(24), 'ntms-folder', children=[], view=MediaView, help_text=HELP), mmc.Node(S(25), 'ntms-folder', children=[], view=DrivesView, help_text=HELP)])


class LibraryView(mmc.ChildrenView):
    def now(self):
        return next((d for d in drives() if d.path == self.node.drive.path), None)

    def actions(self):
        d = self.now()

        def do(what):
            work(self.win, d, what, lambda: self.win.view is self and self.win.update_ui())
        return [('_Eject', lambda: do(593), bool(d and d.full and d.can_eject)), ('In_ventory', lambda: do(595), bool(d))]

    def has_properties(self):
        return True

    def can_properties(self):
        return True

    def properties(self):
        d = self.now()
        if d is not None:
            library_properties(self.win, d)

    scope_properties = properties


class Places(mmc.Node):
    def __init__(self):
        super().__init__(S(17), 'ntms-places', view=PlacesView, help_text=HELP)

    def load_children(self):
        return [Library(d) for d in drives()]

    def follow(self, win):
        """the tree has the drives that are there now"""
        have = {c.drive.path: c for c in self.children()}
        now = {d.path: d for d in drives()}
        for p in [p for p in have if p not in now]:
            win.remove_node(have[p])
        it = win._find_iter(self)
        for p in [p for p in now if p not in have]:
            n = Library(now[p])
            n.parent = self
            self.children().append(n)
            if it is not None:
                win._add_tree_node(it, n)


def requests_node():
    return mmc.Node(S(18), 'ntms-request', children=[], view=RequestsView, help_text=HELP)


def make_node():
    kinds = sorted({d.media_type for d in drives()} or {S(144)})
    pools = mmc.Node(S(16), 'ntms-pool', view=PoolsView, help_text=HELP, children=[
        Pool(t, t, children=[Pool(k, t, k) for k in kinds]) for t in ('Free', 'Import', 'Unrecognized')])
    return mmc.Node(TITLE, 'removable', view=RootView, help_text=HELP, children=[
        pools, Places(), mmc.Node(S(26), 'ntms-queue', children=[], view=QueueView, help_text=HELP), requests_node()])
