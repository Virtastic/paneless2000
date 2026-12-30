# PANELESS Explorer - folder contents (async GIO enumeration, virtual shell folders, file monitors)
import os
import sys
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gio, GLib, GObject
import shellns as ns
sys.path.append('/usr/lib/paneless')
import diskquota
import nearby
import openlist
import exts
import briefcase

ATTRS = ','.join([
    'standard::name', 'standard::display-name', 'standard::type', 'standard::size', 'standard::icon',
    'standard::content-type', 'standard::fast-content-type', 'standard::is-hidden', 'standard::is-backup',
    'standard::is-symlink', 'standard::symlink-target', 'standard::target-uri', 'time::modified',
    'access::can-write', 'access::can-rename', 'access::can-delete', 'access::can-trash',
    'trash::orig-path', 'trash::deletion-date', 'thumbnail::path', 'thumbnail::failed',
    'filesystem::readonly'])


class Item:
    __slots__ = ('uri', 'name', 'gfile', 'info', 'is_dir', 'size', 'mtime', 'tname', 'gicon', 'kind',
                 'extra', 'hidden', 'protected', 'link', 'shared', 'offline', 'sortname', '_lo')

    def __init__(self, uri, name, gfile=None, info=None, is_dir=False, size=-1, mtime=0, tname='',
                 gicon=None, kind='file', extra=None, hidden=False, link=False):
        self.uri = uri; self.name = name; self.gfile = gfile; self.info = info; self.is_dir = is_dir
        self.size = size; self.mtime = mtime; self.tname = tname; self.gicon = gicon; self.kind = kind
        self.extra = extra or {}; self.hidden = hidden; self.link = link
        self.protected = False            # Hidden and System
        self.offline = False              # the double arrow: made available offline
        self.shared = bool(is_dir and not link and gfile is not None and gfile.get_path() in ns.shared_folders())
        self.sortname = name.casefold(); self._lo = None

    @property
    def path(self):
        return self.gfile.get_path() if self.gfile else None

    @property
    def location(self):
        """uri to navigate to when this item is opened as a folder"""
        if self.kind == 'special':
            return self.uri
        if self.kind == 'drive':
            return self.gfile.get_uri() if self.gfile else None
        return ns.norm_uri(self.uri)


HIDE_EXT = True      # Folder Options: "Hide file extensions for known file types"


def gicon_named(*names):
    return Gio.ThemedIcon.new_from_names(list(names))


def launcher_icon(name):
    # not both names in one ThemedIcon: our theme's generic program icon would win over the program's own icon in hicolor
    from gi.repository import Gtk
    return gicon_named(name if Gtk.IconTheme.get_default().has_icon(name) else 'application-x-executable')


def item_from_info(parent, info, folder_uri=None):
    name = info.get_name()
    gf = parent.get_child(name)
    ftype = info.get_file_type()
    is_dir = ftype == Gio.FileType.DIRECTORY
    tgt = info.get_attribute_string('standard::target-uri')
    if ftype in (Gio.FileType.MOUNTABLE, Gio.FileType.SHORTCUT) and tgt:
        is_dir = True
        if gf.has_uri_scheme('network') or gf.has_uri_scheme('smb'):     # a computer or share: its own address, not that of the list it is in
            gf = Gio.File.new_for_uri(ns.re.sub(r'^(smb://[^/]+):445(/|$)', r'\1\2', tgt))
    ctype = info.get_content_type() or info.get_attribute_string('standard::fast-content-type') or ''
    disp = info.get_display_name() or name
    if is_dir and gf.get_path() in ns.OE_DIRS:
        disp = 'Outlook Express'
    path = gf.get_path()
    gicon = info.get_icon()
    kind = 'file'
    extra = {}
    link = info.get_is_symlink()
    if path and path in ns.SPECIAL:
        disp = ns.SPECIAL[path][0]
        gicon = gicon_named(ns.SPECIAL[path][1], 'folder')
    if is_dir and gicon is not None and path and path not in ns.SPECIAL:
        # GIO gives folder-documents etc. for XDG dirs; Win2K shows plain folders outside My Documents
        gicon = gicon_named('folder')
        if '/gvfs/' not in (os.path.realpath(path) if link else path) and briefcase.is_briefcase(path):
            gicon, extra['briefcase'] = gicon_named('paneless-briefcase', 'folder'), not link
    if name.endswith('.desktop') and not is_dir and path:
        de = ns.read_desktop(path)
        if de:
            disp = de.get('Name', disp[:-8])
            ic = de.get('Icon')
            if ic:
                gicon = Gio.FileIcon.new(Gio.File.new_for_path(ic)) if ic.startswith('/') else launcher_icon(ic)
            kind = 'launcher'
            extra['comment'] = de.get('Comment', '')
            extra['exec'] = de.get('Exec', '')
            extra['type'] = de.get('Type', 'Application')
            extra['url'] = de.get('URL', '')
            if de.get('Type') == 'Link' and de.get('URL'):
                is_dir = False
    size = info.get_size() if not is_dir else -1
    mt = info.get_attribute_uint64('time::modified') if info.has_attribute('time::modified') else 0
    if info.has_attribute('trash::orig-path'):
        kind = 'trashitem'
        op = info.get_attribute_byte_string('trash::orig-path')
        extra['orig'] = op
        extra['deleted'] = info.get_attribute_as_string('trash::deletion-date') or ''
        disp = os.path.basename(op) if op else disp
    ct = ns.file_type(ctype, disp if kind == 'trashitem' else name)
    if ct != ctype and kind != 'launcher':
        ctype, gicon = ct, Gio.content_type_get_icon(ct)
    if kind in ('file', 'trashitem') and not is_dir:
        gicon = exts.icon(ctype, disp) or gicon
    tname = ns.type_name(ctype, disp if kind != 'launcher' else name, is_dir)
    if extra.get('briefcase'):
        tname = 'Briefcase'
    if link and not is_dir and kind == 'file':
        tname = 'Shortcut'
    if kind == 'trashitem' and disp.endswith('.desktop') and tgt:      # a deleted shortcut: its name and icon
        de = ns.read_desktop(Gio.File.new_for_uri(tgt).get_path() or '')
        disp = de.get('Name', disp)
        if de.get('Icon'):
            gicon = Gio.FileIcon.new(Gio.File.new_for_path(de['Icon'])) if de['Icon'].startswith('/') else launcher_icon(de['Icon'])
    if kind == 'launcher' and folder_uri == ns.CONTROLPANEL:
        tname = 'Control Panel Applet'
    hidden = info.get_is_hidden() or info.get_is_backup() or name.startswith('.') or name.lower() == 'desktop.ini'
    if HIDE_EXT and kind in ('file', 'trashitem') and not is_dir and '.' in disp.strip('.') and ctype and \
            not exts.shown(ctype, disp) and not openlist.always_ext(ctype):
        base, ext = disp.rsplit('.', 1)
        if base and len(ext) <= 8:
            extra['ext'] = '.' + ext
            disp = base
    if link and ns.own_link(path):          # a shortcut made here or by the user; the links of the system itself are plain folders
        tname, size = 'Shortcut', os.lstat(path).st_size
    elif is_dir:
        link = False
    if kind == 'launcher' and not is_dir and folder_uri not in (ns.CONTROLPANEL, ns.NETWORK, ns.DESKTOP):
        link = True                         # a program shortcut has the arrow too
    if path and os.path.dirname(path) == '/' and (name in ('lost+found', 'swapfile', 'swap.img', 'hiberfil.sys') or
                                                  ns.root_noise(path)):
        hidden = protected = True
    else:                                   # Hidden and System, as attrib shows it
        protected = hidden and bool(path) and (name.lower() in ('desktop.ini', '.hidden') or ns.system_file(path))
    it = Item(gf.get_uri(), disp, gf, info, is_dir, size, mt, tname, gicon, kind, extra, hidden, link)
    it.protected = protected
    return it


def special_items(which):
    out = []
    if which == ns.DESKTOP:
        out.append(Item(Gio.File.new_for_path(ns.DOCS).get_uri(), 'My Documents', Gio.File.new_for_path(ns.DOCS),
                        is_dir=True, tname='System Folder', gicon=gicon_named('folder-documents'), kind='special'))
        out[-1].uri = ns.norm_uri(out[-1].uri)
        out.append(Item(ns.MYCOMPUTER, 'My Computer', None, is_dir=True, tname='System Folder',
                        gicon=gicon_named('computer'), kind='special'))
        out.append(Item(ns.NETWORK, 'My Network Places', Gio.File.new_for_uri('network:///'), is_dir=True,
                        tname='System Folder', gicon=gicon_named('network-workgroup'), kind='special'))
        out.append(Item(ns.TRASH, 'Recycle Bin', Gio.File.new_for_uri(ns.TRASH), is_dir=True, tname='System Folder',
                        gicon=gicon_named('user-trash-full' if ns.trash_count() else 'user-trash'), kind='special'))
        for k, it in enumerate(out):
            it.extra = dict(it.extra or {}, order=k)
    elif which == ns.MYCOMPUTER:
        for letter, name, root, icon, kind, obj in ns.DRIVES.shown():
            it = Item(root.get_uri() if root else 'drive:' + letter, name, root, is_dir=True, tname=kind,
                      gicon=gicon_named(icon), kind='drive', extra={'letter': letter, 'obj': obj})
            if root is not None and root.get_path():
                try:
                    fi = root.query_filesystem_info('filesystem::size,filesystem::free,filesystem::type', None)
                    it.extra['total'] = fi.get_attribute_uint64('filesystem::size')
                    it.extra['free'] = fi.get_attribute_uint64('filesystem::free')
                    it.extra['total'], it.extra['free'] = diskquota.space(root.get_path(), it.extra['total'], it.extra['free'])
                    it.extra['fstype'] = fi.get_attribute_string('filesystem::type') or ''
                except GLib.Error:
                    pass
            out.append(it)
        for k, it in enumerate(out):
            it.extra['order'] = k
        if not ns.no_control_panel():
            out.append(Item(ns.CONTROLPANEL, 'Control Panel', Gio.File.new_for_path(ns.CPL_DIR), is_dir=True,
                            tname='System Folder', gicon=gicon_named('preferences-system'), kind='special',
                            extra={'order': 99}))
    return out


def network_places():
    """My Network Places: Add Network Place, Entire Network and the places that were added"""
    out = []
    add = Gio.File.new_for_path('/usr/share/paneless/nethood/add-network-place.desktop')
    places = Gio.File.new_for_path(ns.netdrives.PLACES)
    try:
        out.append(item_from_info(add.get_parent(), add.query_info(ATTRS, 0, None), ns.NETWORK))
    except GLib.Error:
        pass
    out.append(Item(ns.ENTIRENET, 'Entire Network', Gio.File.new_for_uri('network:///'), is_dir=True,
                    tname='System Folder', gicon=gicon_named('paneless-entire-network'), kind='special'))
    if ns.paneless_policy.on('NoEntireNetwork'):
        out.pop()
    out.append(Item(ns.NEARME, 'Computers Near Me', Gio.File.new_for_uri('network:///'), is_dir=True,
                    tname='System Folder', gicon=gicon_named('paneless-computers-near-me'), kind='special'))
    if ns.paneless_policy.on('NoComputersNearMe'):
        out.pop()
    try:
        for info in places.enumerate_children(ATTRS, 0, None):
            if info.get_name().endswith('.desktop'):
                out.append(item_from_info(places, info, ns.NETWORK))
    except GLib.Error:
        pass
    for k, it in enumerate(out[:3]):
        it.extra = dict(it.extra or {}, order=k)
    for it in out:
        if it.kind == 'launcher':
            it.tname = 'Network Place'
    return out


class FolderModel(GObject.Object):
    """Loads one location asynchronously, in batches, and keeps it up to date with a GFileMonitor."""
    __gsignals__ = {
        'loading': (GObject.SignalFlags.RUN_FIRST, None, (bool,)),
        'items-added': (GObject.SignalFlags.RUN_FIRST, None, (object,)),
        'changed': (GObject.SignalFlags.RUN_FIRST, None, ()),
        'error': (GObject.SignalFlags.RUN_FIRST, None, (str,)),
        'virtual-failed': (GObject.SignalFlags.RUN_FIRST, None, (str, str)),
    }
    BATCH = 256
    kept = ()

    def __init__(self):
        super().__init__()
        self.uri = None
        self.items = []
        self.hidden_count = 0
        self.show_hidden, self.hide_protected = False, True      # Folder Options > View
        self._cancel = None
        self._monitor = None
        self._vm_ids = []
        self._refresh_pending = 0
        self.found = None        # Search Results (searchbar.py)
        self._virtual = None     # provider of the virtual shell folder shown (shellfolders.py)

    def load(self, uri):
        self.cancel()
        old = self.items if self.uri == uri else self.kept if uri == ns.FOUND else []
        if self.uri == ns.FOUND:
            self.kept = self.items
        self.uri = uri
        self.items = []
        self.hidden_count = 0
        self.emit('loading', True)
        if uri in ns.VFOLDERS:
            self._load_virtual(uri)
            return
        if uri == ns.FOUND:
            self.items = self.found.items(old) if self.found is not None else []
            self.emit('items-added', list(self.items))
            self.emit('loading', False)
            return
        if uri == ns.NETWORK:                       # Win2K: a short list, the network itself is under Entire Network
            self.items = network_places()
            os.makedirs(ns.netdrives.PLACES, exist_ok=True)
            self._monitor = Gio.File.new_for_path(ns.netdrives.PLACES).monitor_directory(0, None)
            self._monitor.connect('changed', self._on_monitor)
            self.emit('items-added', list(self.items))
            self.emit('loading', False)
            return
        if uri in (ns.DESKTOP, ns.MYCOMPUTER):
            self.items = special_items(uri)
            if uri == ns.DESKTOP:
                self._enumerate(Gio.File.new_for_path(ns.DESKDIR), keep=True)
                self._watch_trash()
            else:
                self._watch_volumes()
                self.emit('items-added', list(self.items))
                self.emit('loading', False)
            return
        if uri in (ns.ENTIRENET, ns.NEARME):
            nearby.get().listeners.append(self._schedule_refresh)
        gf = ns.gfile_for(uri)
        self._enumerate(gf)

    def _load_virtual(self, uri):
        import shellfolders
        prov = self._virtual = shellfolders.get(uri)
        token = self._token = object()

        def done(items, error=None):
            if self._token is not token or self.uri != uri:
                return False            # the window went somewhere else meanwhile
            if error is not None:
                self.emit('virtual-failed', uri, str(error))
                return False
            self.items = list(items)
            self.emit('items-added', list(self.items))
            self.emit('loading', False)
            return False
        prov.subscribe(self._schedule_refresh)
        prov.load(done)

    def cancel(self):
        self._token = None
        ns.WATCHERS.discard(self)
        if self.uri in (ns.ENTIRENET, ns.NEARME) and self._schedule_refresh in nearby.get().listeners:
            nearby.get().listeners.remove(self._schedule_refresh)
        if self._virtual is not None:
            self._virtual.unsubscribe(self._schedule_refresh)
            self._virtual = None
        if self._cancel:
            self._cancel.cancel()
            self._cancel = None
        if self._monitor:
            self._monitor.cancel()
            self._monitor = None
        vm = ns.DRIVES.monitor
        for i in self._vm_ids:
            try:
                vm.disconnect(i)
            except Exception:
                pass
        self._vm_ids = []

    def _watch_volumes(self):
        vm = ns.DRIVES.monitor
        for sig in ns.DRIVES.SIGNALS:
            self._vm_ids.append(vm.connect(sig, lambda *a: self._schedule_refresh()))

    def _watch_trash(self):
        try:
            m = Gio.File.new_for_uri(ns.TRASH).monitor_directory(Gio.FileMonitorFlags.NONE, None)
            m.connect('changed', lambda *a: self._schedule_refresh())
            self._trash_mon = m
        except GLib.Error:
            pass

    def _schedule_refresh(self):
        if self._refresh_pending:
            return
        self._refresh_pending = GLib.timeout_add(300, self._do_refresh)

    def _do_refresh(self):
        self._refresh_pending = 0
        self.emit('changed')
        return False

    def _enumerate(self, gf, keep=False):
        self._cancel = Gio.Cancellable()
        cancel = self._cancel
        self._gf = gf
        if gf.get_uri_scheme() in ns.SERVERS or (gf.get_path() or '').startswith(ns.netpath.NET + '/'):         # a server tells nobody what changes there
            ns.WATCHERS.add(self)
        try:
            self._monitor = gf.monitor_directory(Gio.FileMonitorFlags.WATCH_MOVES, None)
            self._monitor.set_rate_limit(500)
            self._monitor.connect('changed', self._on_monitor)
        except GLib.Error:
            self._monitor = None
        if self.uri in (ns.MYCOMPUTER,):
            return

        twins = {it.name + '.desktop' for it in self.items} if keep else ()

        def on_enum(src, res):
            if cancel.is_cancelled():
                return
            try:
                en = src.enumerate_children_finish(res)
            except GLib.Error as e:
                if keep:
                    self.emit('items-added', list(self.items))
                elif not self._add_nearby():
                    self.emit('error', e.message)
                self.emit('loading', False)
                return
            if keep:
                self.emit('items-added', list(self.items))
            en.next_files_async(self.BATCH, GLib.PRIORITY_DEFAULT, cancel, on_next, en)

        def on_next(en, res, _en):
            if cancel.is_cancelled():
                return
            try:
                infos = en.next_files_finish(res)
            except GLib.Error as e:
                self.emit('loading', False)
                return
            if not infos:
                self._add_nearby()
                en.close_async(GLib.PRIORITY_LOW, None, None, None)
                self.emit('loading', False)
                return
            batch = []
            for info in infos:
                if keep and info.get_name() in twins:   # the desktop's own launchers for My Computer, Recycle Bin ...
                    continue
                if self.uri == ns.NEARME and not ns.re.match(r'smb://[^/]', info.get_attribute_string('standard::target-uri') or ''):
                    continue
                it = item_from_info(gf, info, self.uri)
                if self.uri.startswith('smb:'):
                    it.uri = ns.netpath.back(it.uri)
                    it.offline = ns.netpath.pinned(it.uri)
                if self.uri == ns.CONTROLPANEL and not ns.paneless_policy.cpl_shown(info.get_name(), it.name):
                    continue                 # gpedit.msc
                if it.hidden and self.uri == ns.CONTROLPANEL:
                    continue                 # no folder in Win2K: its helper files never show
                if it.hidden and (not self.show_hidden or self.hide_protected and it.protected):
                    self.hidden_count += 1
                    continue
                batch.append(it)
            if self.uri and ns.path_of(self.uri) == ns.DOCS and not getattr(self, '_mydocs_added', False):
                self._mydocs_added = True
                for p in ns.MYDOCS_CHILDREN:
                    if os.path.isdir(p):
                        g = Gio.File.new_for_path(p)
                        batch.append(Item(g.get_uri(), ns.SPECIAL[p][0], g, is_dir=True, tname='File Folder',
                                          gicon=gicon_named(ns.SPECIAL[p][1], 'folder'), kind='file',
                                          mtime=int(os.stat(p).st_mtime)))
            if os.path.realpath(ns.path_of(self.uri) or '') == '/home' and not self._mydocs_added and os.path.isdir(ns.ALL_USERS):
                self._mydocs_added = True        # C:\home has All Users in it
                g = Gio.File.new_for_path(ns.ALL_USERS)
                batch.append(Item(g.get_uri(), 'All Users', g, is_dir=True, tname='File Folder', gicon=gicon_named('folder'),
                                  kind='file', mtime=int(os.stat(ns.ALL_USERS).st_mtime)))
            self.items.extend(batch)
            self.emit('items-added', batch)
            en.next_files_async(self.BATCH, GLib.PRIORITY_DEFAULT, cancel, on_next, en)

        self._mydocs_added = False
        gf.enumerate_children_async(ATTRS, Gio.FileQueryInfoFlags.NONE, GLib.PRIORITY_DEFAULT, cancel, on_enum)

    def _add_nearby(self):
        """The computers that GVfs left out of its list -> were there any?"""
        if self.uri not in (ns.ENTIRENET, ns.NEARME):
            return False
        have = {(it.gfile.get_uri() if it.gfile else it.uri).rstrip('/').lower() for it in self.items}
        more = [Item(u, name, Gio.File.new_for_uri(u), is_dir=True, tname=ns.type_name('', name, True), gicon=gicon_named('network-server'), kind='file')
                for name, u in nearby.get().computers() if u.rstrip('/').lower() not in have]
        self.items.extend(more)
        if more:
            self.emit('items-added', more)
        return bool(more)

    def _on_monitor(self, mon, f, other, ev):
        if ev in (Gio.FileMonitorEvent.CREATED, Gio.FileMonitorEvent.DELETED, Gio.FileMonitorEvent.MOVED_IN,
                  Gio.FileMonitorEvent.MOVED_OUT, Gio.FileMonitorEvent.RENAMED,
                  Gio.FileMonitorEvent.CHANGES_DONE_HINT, Gio.FileMonitorEvent.ATTRIBUTE_CHANGED):
            self._schedule_refresh()
