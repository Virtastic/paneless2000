"""test only: the real Explorer with a made-up volume monitor.
/tmp/t/drives.json: [{"dev": "sr0", "name": "", "root": "", "media": false, "bad": false}, ...]
name = volume name (a volume exists when it is set), root = where it mounts. Rewrite the file = devices change."""
import json, os, runpy, sys
R = '/usr/lib/paneless-explorer'
sys.path.insert(0, R)
import gi
gi.require_version('Gtk', '3.0'); gi.require_version('Gdk', '3.0')
from gi.repository import Gio, GLib, GObject
import shellns as ns
STATE = '/tmp/t/drives.json'


class D(GObject.Object, Gio.Drive):
    def __init__(self, dev): super().__init__(); self.dev = dev; self.vol = None; self.media = False
    def do_get_name(self): return 'Fake ' + self.dev
    def do_get_icon(self): return Gio.ThemedIcon.new('drive-removable-media')
    def do_has_volumes(self): return self.vol is not None
    def do_get_volumes(self): return [self.vol] if self.vol else []
    def do_is_media_removable(self): return True
    def do_is_removable(self): return True
    def do_has_media(self): return self.media
    def do_can_eject(self): return True
    def do_can_stop(self): return False
    def do_get_identifier(self, kind): return '/dev/' + self.dev if kind == 'unix-device' else None
    def do_eject_with_operation(self, flags, op, c, cb, *d):
        t = Gio.Task.new(self, c, cb, None); t.return_error(GLib.Error.new_literal(Gio.io_error_quark(), 'busy', 26)) if self.media else t.return_boolean(True)
    def do_eject_with_operation_finish(self, res): return res.propagate_boolean()


class V(GObject.Object, Gio.Volume):
    def __init__(self, d, name, root, bad): super().__init__(); self.d, self.n, self.root, self.bad = d, name, root, bad; self.m = Mt(self, root) if root else None
    def do_get_name(self): return self.n
    def do_get_drive(self): return self.d
    def do_get_mount(self): return self.m
    def do_can_eject(self): return True
    def do_can_mount(self): return True
    def do_get_identifier(self, kind): return '/dev/' + self.d.dev if kind == 'unix-device' else None


class Mt(GObject.Object, Gio.Mount):
    def __init__(self, v, root): super().__init__(); self.v, self.r = v, root
    def do_get_name(self): return self.v.n
    def do_get_root(self): return Gio.File.new_for_path(self.r)
    def do_get_volume(self): return self.v
    def do_get_drive(self): return self.v.d
    def do_can_eject(self): return True
    def do_can_unmount(self): return True


class M(GObject.Object):
    __gsignals__ = {s: (GObject.SignalFlags.RUN_FIRST, None, (object,)) for s in ns.Drives.SIGNALS}
    def __init__(self):
        super().__init__(); self.drives = {}; self.read()
        self.mon = Gio.File.new_for_path(STATE).monitor_file(0, None); self.mon.connect('changed', self.ev)
    def ev(self, m, f, o, e):
        if e == Gio.FileMonitorEvent.CHANGES_DONE_HINT:
            self.read(); [d.emit('changed') for d in list(self.drives.values())]; self.emit('drive-changed', None)
    def read(self):
        rows = json.load(open(STATE)); keep = {}
        for r in rows:
            d = keep[r['dev']] = self.drives.get(r['dev']) or D(r['dev'])
            d.media = r.get('media', bool(r.get('name')))
            d.vol = V(d, r['name'], r.get('root'), r.get('bad')) if r.get('name') else None
        self.drives = keep
    def get_mounts(self): return [d.vol.m for d in self.drives.values() if d.vol and d.vol.m]
    def get_volumes(self): return [d.vol for d in self.drives.values() if d.vol]
    def get_connected_drives(self): return list(self.drives.values())


ns.DRIVES.monitor = M()
sys.argv[0] = R + '/explorer.py'
runpy.run_path(sys.argv[0], run_name='__main__')
