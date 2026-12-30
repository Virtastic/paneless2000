def cut(a, b, new):
    """Replace from text a up to (not including) text b."""
    def f(s):
        if s.count(a) != 1 or b not in s: sys.exit('not found: ' + a)
        i = s.index(a); return s[:i] + new + s[s.index(b, i):]
    return f

topic('01-performance-console',
      (A + 'main.py', 'msinfo32 [args]', 'msinfo32|perfmon [args]'),
      (A + 'main.py', "    'msinfo32': ('snap_sysinfo', 'System Information'),\n", "    'msinfo32': ('snap_sysinfo', 'System Information'),\n    'perfmon': ('snap_perf', 'Performance'),\n"),
      (A + 'snap_misc.py', cut('def perflogs_node():', 'def removable_node():', 'def perflogs_node():\n    import snap_perflogs\n    return snap_perflogs.make_node()\n\n\n'), ''),
      ('apps/rootfs/usr/local/bin/paneless-cpl', "'perfmon': ['paneless-taskmgr']}", "'perfmon': ['perfmon', 'paneless-taskmgr']}"))
topic('02-users-groups-shares-really-change',
      (A + 'snap_misc.py', cut('# ---------------------------------------------------------------- Local Users and Groups', '# ---------------------------------------------------------------- Logical Drives',
       '''# ---------------------------------------------------------------- Local Users and Groups, Shared Folders
def users_node():
    import snap_users
    return snap_users.make_node()


def shares_node():
    import snap_shares
    return snap_shares.make_node()


'''), ''),
      (A + 'snap_misc.py', 'import grp\nimport os\nimport pwd\nimport subprocess\n', 'import os\n'))
topic('03-property-sheets-no-minimize',
      (A + 'w2kui.py', "        self.get_style_context().add_class('w2k-sheet')\n", "        self.get_style_context().add_class('w2k-sheet')\n        self.connect('realize', lambda w: w.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE))\n"))
V, K = A + 'volumes.py', A + 'snap_disk.py'
topic('04-disk-management-really-changes-disks',
      (V, '''            if children and st - pos > 8 * 1024 * 1024:
                parts.append(_unalloc(st - pos))
''', '''            if children and st - pos > 8 * 1024 * 1024:
                parts.append(_unalloc(st - pos, b, pos))
            if not children and not c.get('fstype') and not _mount(c):
                if size:                         # nothing on this disk yet, or an empty partition table
                    parts.append(_unalloc(size, b, 1024 * 1024, not c.get('pttype')))
                continue
'''),

      (V, '            parts.append(_unalloc(size - pos))\n', '            parts.append(_unalloc(size - pos, b, pos))\n'),
      (V, '''def _unalloc(n):
    return {'size': n, 'kind': 'unalloc', 'vol': None, 'bold': False,
''', '''def _unalloc(n, disk, offset, blank=False):
    """Free space; 'free' is what Create Partition needs."""
    return {'size': n, 'kind': 'unalloc', 'vol': None, 'bold': False,
            'free': Volume(path=disk['path'], size=disk.get('size') or 0, offset=offset, free_size=n, blank=blank, rom=False,
                           volname='', fs_display='', status='Unallocated'),
'''),
      (V, '''        e.set_text(v.label)
        e.set_editable(False)
''', '''        e.set_text(v.label)
        import diskops
        can = v.fs in diskops.LABEL_MAX and diskops.allowed(v)
        e.set_editable(can)
        if can:
            e.set_max_length(diskops.LABEL_MAX[v.fs])
            e.connect('changed', self.changed)

            def rename():
                try:
                    diskops.do_label(v, e.get_text().strip())
                except (OSError, diskops.GLib.Error) as x:
                    if diskops.error(x):
                        w2kui.msgbox(self, diskops.error(x), 'Disk Management', 'error')
                    return False
            self.on_apply = rename
'''),
      (V, "                 'Check _Now...', None),\n", "                 'Check _Now...', lambda: diskops.check_now(self, v)),\n"),
      (V, '            b.set_sensitive(bool(cmd and shutil.which(cmd[0])))\n            if cmd:\n',
          '''            b.set_sensitive(callable(cmd) or bool(cmd and shutil.which(cmd[0])))
            if callable(cmd):
                b.set_sensitive(v.fs in diskops.LABEL_MAX)
                b.connect('clicked', lambda _b, cmd=cmd: cmd())
            elif cmd:
'''),
      (K, '"""Disk Management snap-in (diskmgmt.msc), read-only, from `lsblk -J -b`.\n', '"""Disk Management snap-in (diskmgmt.msc): shows `lsblk -J -b`, changes disks through diskops.py (UDisks).\n'),
      (K, 'import mmc  # noqa: E402\n', 'import diskops  # noqa: E402\nimport mmc  # noqa: E402\n'),
      (K, """'Drive letters are assigned for display only: C: is the root file system. This '
        'view is read-only; use the Ubuntu disk tools to change partitions.')""",
          """'Drive letters are assigned for display only: C: is the root file system. '
        'Right-click a partition or free space of another disk to format, delete or create a partition. The '
        'disk that Windows is installed on cannot be changed here.')"""),
      (K, "                if p.get('vol') is not None and p['vol'] is sel:\n", "                if (p.get('vol') or p.get('free')) is (sel or self.view.sel_free) is not None:\n"),
      (K, "                self.hits.append((bx, by, bw, bh, p.get('vol')))\n", "                self.hits.append((bx, by, bw, bh, p.get('vol'), p.get('free')))\n"),
      (K, '        for (x, y, ww, hh, vol) in self.hits:\n', '        for (x, y, ww, hh, vol, free) in self.hits:\n'),
      (K, '                self.view.select_volume(vol)\n', '                self.view.select_volume(vol, free)\n'),
      (K, '        self.sel_volume = None\n        self.list = mmc', '        self.sel_volume = self.sel_free = None\n        self.busy = False\n        self.list = mmc'),
      (K, '        disks, vols = res\n        self.vols = vols\n', '''        disks, vols = res
        self.vols, self.disks = vols, disks
        self.sel_volume = self.sel_free = None
        self.busy = False
'''),
      (K, '''    def _list_sel(self):
        self.sel_volume = self.list.selected()
''', '''    def show_status(self, v):
        """While a change runs: its name in the Status column and in the graph; no second change at the same time."""
        self.busy = True
        for row in self.list.store:
            if row[len(COLS) + 1] is v:
                row[5] = v.status
        for d in self.disks:
            for p in d['parts']:
                if v in (p.get('vol'), p.get('free')):
                    p['lines'][-1] = v.status
        self.graph.queue_draw()
        self.win.update_ui()

    def _list_sel(self):
        self.sel_volume = self.list.selected()
        if self.sel_volume is not None:
            self.sel_free = None
'''),
      (K, '    def select_volume(self, vol):\n        self.sel_volume = vol\n', '    def select_volume(self, vol, free=None):\n        self.sel_volume, self.sel_free = vol, None if vol else free\n'),
      (K, '        v = self.sel_volume\n        mounted = bool(v and v.mount)\n', '''        v, f = self.sel_volume, self.sel_free
        mounted = bool(v and v.mount)
        part = v is not None and os.path.exists('/sys/class/block/%s/partition' % v.name)
        can, new = not self.busy and diskops.allowed(v), not self.busy and diskops.allowed(f)
        if f is not None:
            return [('_Create Partition...', lambda: diskops.create_partition(self, f), new), mmc.SEP, ('Rescan Dis_ks', self.refresh, True)]
'''),
      (K, "                ('_Mark Partition Active', None, False),\n", "                ('_Mark Partition Active', lambda: diskops.mark_active(self, v), can and part and v.pttype == 'dos'),\n"),
      (K, "                ('_Format...', None, False),\n", "                ('_Format...', lambda: diskops.format_volume(self, v), can),\n"),
      (K, "                ('_Delete Partition...', None, False),\n", "                ('_Delete Partition...', lambda: diskops.delete_partition(self, v), can and part),\n"),
      (V, "                  parttype=c.get('parttypename') or '')\n", "                  parttype=c.get('parttypename') or '', pttype=c.get('pttype') or '')\n"))
SEC = 'security/rootfs/usr/local/lib/paneless/security/'
TM = SEC + 'taskmgr.py'
topic('05-task-manager-views-priority',
      (SEC + 'w2k.py', '''    tw, th = text_size(probe, msg, width=tw_max)
    if tw < tw_max and "\\n" not in msg:
        tw, th = text_size(probe, msg)
''', '''    tw, th = text_size(probe, msg)
    wrap = tw > tw_max                           # a wrapped text can be a little narrower than tw_max
    if wrap:
        tw, th = text_size(probe, msg, width=tw_max)
'''),
      (SEC + 'w2k.py', 'width=tw_max if tw >= tw_max - 1 else None)', 'width=tw_max if wrap else None)'),
      (TM, '''        # icon, task, status, xid
        self.app_store = Gtk.ListStore(GdkPixbuf.Pixbuf, str, str, GObject.TYPE_ULONG)
''', '''        # icon, task, status, xid, large icon
        self.app_store = Gtk.ListStore(GdkPixbuf.Pixbuf, str, str, GObject.TYPE_ULONG, GdkPixbuf.Pixbuf)
'''),
      (TM, '''        self.app_tv.connect("button-press-event", self.app_menu)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
''', '''        self.app_tv.connect("button-press-event", self.app_menu)
        # View > Large Icons and Small Icons: the same list; what is selected there is selected here
        self.app_iv = Gtk.IconView(model=self.app_store, text_column=1, pixbuf_column=0)
        self.app_iv.set_selection_mode(Gtk.SelectionMode.BROWSE)
        self.app_iv.connect("item-activated", lambda *_: self.switch_to())
        self.app_iv.connect("selection-changed", self._icon_selected)
        self.app_iv.connect("button-press-event", self.app_menu)
        self.app_icons = Gtk.ScrolledWindow(shadow_type=Gtk.ShadowType.IN)
        self.app_icons.add(self.app_iv)
        self.app_list = sw
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
'''),
      (TM, '''        box.pack_start(sw, True, True, 0)
        bb = Gtk.Box(spacing=4)
''', '''        box.pack_start(sw, True, True, 0)
        box.pack_start(self.app_icons, True, True, 0)
        bb = Gtk.Box(spacing=4)
'''),
      (TM, '''    def build_procs(self):
''', '''    def _icon_selected(self, iv):
        p = iv.get_selected_items()
        if p:
            self.app_tv.get_selection().select_path(p[0])

    def set_view(self, how):
        self.opt["view"] = how
        self.save_conf()
        self.app_list.set_visible(how == "details")
        self.app_icons.set_visible(how != "details")
        large = how == "large"
        self.app_iv.set_pixbuf_column(4 if large else 0)
        self.app_iv.set_item_orientation(Gtk.Orientation.VERTICAL if large else Gtk.Orientation.HORIZONTAL)
        self.app_iv.set_item_width(75 if large else 160)
        self.app_iv.set_item_padding(6 if large else 1)
        self.app_iv.set_row_spacing(6 if large else 0)

    def build_procs(self):
'''),
      (TM, '"percpu": False, "kernel": False, "tab": 0}', '"percpu": False, "kernel": False, "tab": 0, "view": "details"}'),
      (TM, '''                    elif k == "tab" and val.isdigit():
''', '''                    elif k == "view" and val in ("large", "small", "details"):
                        self.opt[k] = val
                    elif k == "tab" and val.isdigit():
'''),
      (TM, '''        self.show_all()
        self.nb.set_current_page(self.opt.get("tab", 0))
''', '''        self.show_all()
        self.set_view(self.opt["view"])
        self.nb.set_current_page(self.opt.get("tab", 0))
'''),
      (TM, '''            for lbl, act in (("Lar_ge Icons", False), ("S_mall Icons", False), ("_Details", True)):
                self._item(vmenu, lbl, None, check=act, radio_group=grp)
''', '''            for lbl, how in (("Lar_ge Icons", "large"), ("S_mall Icons", "small"), ("_Details", "details")):
                self._item(vmenu, lbl, lambda how=how: self.set_view(how), check=self.opt["view"] == how, radio_group=grp)
'''),
      (TM, 'store.append([w.get_mini_icon(), name, st, xid])', 'store.append([w.get_mini_icon(), name, st, xid, w.get_icon()])'),
      (TM, '''                if r[3] == sel:
                    self.app_tv.get_selection().select_iter(r.iter)
''', '''                if r[3] == sel:
                    self.app_tv.get_selection().select_iter(r.iter)
                    self.app_iv.select_path(r.path)
'''),
      (TM, '''    def app_menu(self, tv, ev):
        if ev.button != 3:
            return False
        p = tv.get_path_at_pos(int(ev.x), int(ev.y))
        if p:
            tv.get_selection().select_path(p[0])
''', '''    def app_menu(self, tv, ev):
        if ev.button != 3:
            return False
        p = tv.get_path_at_pos(int(ev.x), int(ev.y))
        if p:
            (tv.select_path if tv is self.app_iv else tv.get_selection().select_path)(p if tv is self.app_iv else p[0])
'''),
      (TM, '''            if any(x.get_xid() == xid for x in self._app_windows()):
                self.end_program_dialog(name, pid)
            return False
        GLib.timeout_add(5000, check)
''', '''            wins = self._app_windows()
            if not any(x.get_xid() == xid for x in wins):
                return False
            # a hung program gets its End Program box from the window manager: show that one, not a second one from here
            for x in wins:
                if x.get_name() == "End Program - " + name:
                    x.make_above()               # Task Manager is Always On Top and would cover it
                    x.activate(self.ts())
                    return False
            tries.append(1)
            if len(tries) < 9:
                return True
            self.end_program_dialog(name, pid)
            return False
        tries = []
        GLib.timeout_add(1000, check)
'''),
      (TM, '''        msg = ("This program is not responding.\\n\\nTo return''', '''        msg = ("Windows cannot end this program. It may need more time to complete an operation.\\n\\nTo return'''),
      (TM, '''icon=None, buttons=("_End Now", "Cancel"),
                        default=0,''', '''icon=None, buttons=("_End Now", "Cancel"),
                        default=1,'''),
      (TM, '''        pid, _ = self.selected_pid()
        if pid is None:
            return
        try:
            os.setpriority(os.PRIO_PROCESS, pid, nice)
        except (PermissionError, OSError):
            w2k.message_box(self, "Unable to Change Priority",
                            "The operation could not be completed.\\n\\nAccess is denied.", icon="warning")
''', '''        pid, _ = self.selected_pid()
        if not pid:
            return

        def failed():
            w2k.message_box(self, "Unable to Change Priority",
                            "The operation could not be completed.\\n\\nAccess is denied.", icon="warning")

        def done(i):
            if i != 0:
                return
            try:
                if os.stat("/proc/%d" % pid).st_uid != os.getuid():
                    return failed()
                os.setpriority(os.PRIO_PROCESS, pid, nice)
            except PermissionError:              # Linux lets only an administrator raise a priority: ask for the password
                p = subprocess.Popen(["pkexec", "/usr/bin/renice", "-n", str(nice), "-p", str(pid)],
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                GLib.child_watch_add(GLib.PRIORITY_DEFAULT, p.pid,
                                     lambda _p, st: failed() if os.waitstatus_to_exitcode(st) not in (0, 126) else None)
            except OSError:
                failed()
        w2k.message_box(self, "Task Manager Warning", "WARNING: Changing the priority class of this process may cause "
                        "undesired results including system instability. Are you sure you want to change the priority "
                        "class?", icon="warning", buttons=("_Yes", "_No"), default=1, on_done=done, text_width=330)
'''))
SV = A + 'snap_services.py'
topic('07-services-stop-really-stops',
      (SV, 'import mmc  # noqa: E402\n', 'import diskops  # noqa: E402\nimport mmc  # noqa: E402\n'),
      (SV, '''class ServicesView(mmc.ListView):
''', '''# Stopping one of these ends the session or the computer's own control of it: Stop is grey, as for RPC in Windows
CRITICAL = ('dbus.service', 'dbus-broker.service', 'systemd-logind.service', 'lightdm.service', 'display-manager.service',
            'systemd-journald.service', 'systemd-udevd.service', 'polkit.service')


def critical(unit):
    return unit in CRITICAL or unit.startswith(('user@', 'user-runtime-dir@'))


def stops_too(unit):
    """What else has to stop: active units that need this one, and the sockets and timers that would start it again."""
    out, todo = [], [unit]
    while todo:
        p = systemd.unit_props(todo.pop())
        for k in ('RequiredBy', 'RequisiteOf', 'BoundBy', 'ConsistsOf', 'TriggeredBy'):
            for u in p.get(k) or []:
                if u != unit and u not in out and systemd.unit_props(u).get('ActiveState') in ('active', 'activating', 'reloading'):
                    out.append(u)
                    todo.append(u)
    return out


class ServicesView(mmc.ListView):
'''),
      (SV, '''                    self.tv.get_selection().select_iter(row.iter)
                    break
''', '''                    self.tv.get_selection().select_iter(row.iter)
                    GLib.idle_add(lambda p=row.path: self.tv.scroll_to_cell(p, None, False, 0, 0) and False)
                    break
'''),
      (SV, '''    def _started(self, res):
        if isinstance(res, GLib.Error):
            self._finish(False, res.message)
            return
''', '''    def _started(self, res):
        if isinstance(res, GLib.Error):
            self._finish(False, res.message)
            return
        if self.what == 'start':                 # with the sockets and timers that Stop stopped
            for u in systemd.unit_props(self.svc.unit).get('TriggeredBy') or []:
                p = systemd.unit_props(u)
                if p.get('UnitFileState') == 'enabled' and p.get('ActiveState') == 'inactive':
                    systemd.call_async('StartUnit', '(ss)', (u, 'replace'), lambda _r: None)
'''),
      (SV, "            'stop': bool(s) and active,\n", "            'stop': bool(s) and active and not critical(s.unit),\n"),
      (SV, "            'restart': bool(s) and active,\n", "            'restart': bool(s) and active and not critical(s.unit),\n"),
      (SV, "            'pause': bool(s) and active and st[1] and not st[2],\n", "            'pause': bool(s) and active and st[1] and not st[2] and not critical(s.unit),\n"),
      (SV, '''        if s is None:
            return
        ServiceControl(self.win''', '''        if s is None:
            return
        if what == 'stop' and not self.stop_others(s):
            return
        ServiceControl(self.win'''),
      (SV, '''VERB = {'start': ''', '''    def stop_others(self, s):
        """The "Stop Other Services" question of Windows 2000; False = do not stop."""
        try:
            others = stops_too(s.unit)
        except GLib.Error:
            return True
        name = {row[-2].unit: row[-2].display for row in self.store}
        if any(critical(u) or not u.endswith(('.service', '.socket', '.timer', '.path')) for u in others):
            w2kui.msgbox(self.win, 'The %s service cannot be stopped: Windows needs it to run.' % s.display, 'Services', 'error')
            return False
        if not others:
            return True
        store = Gtk.ListStore(str)
        for u in others:
            store.append([name.get(u, u)])
        tv = Gtk.TreeView(model=store, headers_visible=False)
        tv.append_column(Gtk.TreeViewColumn('', Gtk.CellRendererText(), text=0))
        d, run = diskops.box(self.win, 'Stop Other Services', [], (
            w2kui.label('When %s stops, these other services will also stop:' % s.display, wrap=True), w2kui.white_scroller(tv, 330, 90),
            w2kui.label('Do you want to stop these services?')), '_Yes', '_No')
        ok = run()
        d.destroy()
        if ok:
            try:
                for u in others:                 # first what would start it again
                    systemd.call('StopUnit', '(ss)', (u, 'replace'), interactive=True, timeout=600000)
            except GLib.Error as e:
                w2kui.msgbox(self.win, 'Could not stop the %s service on Local Computer.\\n\\n%s' % (s.display, e.message), 'Services', 'error')
                return False
        return ok


VERB = {'start': '''),
      (SV, '''            self._finish(False, 'The service did not start (state: %s, %s).'
                         % (st, p.get('SubState', '')))
''', '''            self._finish(False, 'The service did not start (state: %s, %s).'
                         % (st, p.get('SubState', '')))
        elif self.what == 'stop' and st in ('active', 'activating', 'reloading'):
            self._finish(False, 'The service is still running, or something started it again at once.')
'''),
      (SV, '''        e.set_tooltip_text('systemd services take their arguments from the unit file.')
''', '''        e.set_sensitive(False)                   # a Linux service has no start parameters
'''),
      (SV, '''        self.btn['stop'].set_sensitive(active)
        self.btn['pause'].set_sensitive(active and''', '''        fixed = critical(self.svc.unit)
        self.startup.set_sensitive(not fixed)
        self.btn['stop'].set_sensitive(active and not fixed)
        self.btn['pause'].set_sensitive(active and not fixed and'''))
EV, DV = A + 'snap_events.py', A + 'snap_devmgr.py'
topic('08-event-viewer-clear-device-driver',
      (A + 'mmc.py', '''    def do_export(self):
        rows = self.view.export_rows() if self.view else None
        if not rows:
            return
''', '''    def do_export(self):
        """True when the list was written to a file."""
        saved = False
        rows = self.view.export_rows() if self.view else None
        if not rows:
            return saved
'''),
      (A + 'mmc.py', '''                    w.writerows(data)
            except OSError as e:
                w2kui.msgbox(self, str(e), self.app_title, 'error')
        d.destroy()
''', '''                    w.writerows(data)
                saved = True
            except OSError as e:
                w2kui.msgbox(self, str(e), self.app_title, 'error')
        d.destroy()
        return saved
'''),
      (EV, '''        r = w2kui.msgbox(self.win, 'Do you want to save "%s" before clearing it?' % name,
                         'Event Viewer', 'question', ('_Yes', '_No', 'Cancel'), 0)
        if r == 2 or r < 0:
            return
        if r == 0:
            self.win.do_export()
''', '''        r = w2kui.msgbox(self.win, 'Do you want to save "%s" before clearing it?\\n\\nThe Application, Security and System logs are '
                         'kept in one file: all three are cleared.' % name,
                         'Event Viewer', 'question', ('_Yes', '_No', 'Cancel'), 0)
        if r not in (0, 1) or r == 0 and not self.win.do_export():
            return                               # not saved: nothing is cleared
'''),
      (DV, 'from gi.repository import Gdk, Gtk  # noqa: E402\n', 'from gi.repository import Gdk, Gio, GLib, Gtk  # noqa: E402\n'),
      (DV, "                     'Up_date Driver...', None)):\n", "                     'U_pdate Driver...', self._update_driver)):\n"),
      (DV, '''    def _details(self, mi):
''', '''    def _update_driver(self):
        """Drivers are part of the kernel and firmware packages: Windows Update brings the new ones."""
        if w2kui.msgbox(self, 'The drivers for this device are part of Windows and are updated by Windows Update.\\n\\nDo you want to '
                        'start Windows Update now?', 'Update Driver', 'question', ('_Yes', '_No'), 0) == 0:
            ctx = self.get_display().get_app_launch_context()
            ctx.set_timestamp(Gtk.get_current_event_time())
            try:
                Gio.AppInfo.create_from_commandline('paneless-windowsupdate', None, 0).launch([], ctx)
            except GLib.Error as e:
                w2kui.msgbox(self, e.message, 'Update Driver', 'error')

    def _details(self, mi):
'''),
      ('admintools/rootfs/usr/local/libexec/paneless-admintools-helper', '''        dname = os.path.basename(os.path.realpath(drv))
''', '''        dname = os.path.basename(os.path.realpath(drv))
        if re.match(r'max98|snd_soc', dname):       # Pixelbook speaker amplifiers: their volume limits must stay in force
            die('This device cannot be disabled: it protects the speakers. Mute the sound instead.')
'''))
MENUS = lambda M: (
      (M, '''def build_menu(items, accel=None):
    menu = Gtk.Menu()
''', '''def build_menu(items, accel=None, menu=None):
    menu = menu or Gtk.Menu()
'''),
      (M, '''            mi.connect('select', lambda m, fn=fn: m.set_submenu(build_menu(fn())))
''', '''            mi.fill = fn
'''),
      (M, '''        self.menuband.pack_start(self.menubar, False, False, 6)
''', '''        self.menubar.connect('button-press-event', self._fill_menus)
        self.menuband.pack_start(self.menubar, False, False, 6)
'''),
      (M, '''    # ---- menus ------------------------------------------------------------------------
''', '''    # ---- menus ------------------------------------------------------------------------
    def _fill_menus(self, *_):
        """Fill Action and View just before one of them opens. A menu is never replaced: the open one holds the mouse and
        the keyboard, and a window whose open menu goes away reacts to nothing any more."""
        for mi in self.menubar.get_children():
            m = mi.get_submenu()
            if not m.get_visible():
                for c in m.get_children():
                    c.destroy()
                build_menu(mi.fill(), menu=m)
        return False

'''),
      (M, '''    def _key(self, w, ev):
''', '''    def _key(self, w, ev):
        if ev.keyval in (Gdk.KEY_Alt_L, Gdk.KEY_Alt_R, Gdk.KEY_F10) or ev.state & Gdk.ModifierType.MOD1_MASK:
            self._fill_menus()
'''))
topic('09-consoles-menus-and-delete-key',
      (A + 'mmc.py', "        self.tree.connect('button-press-event', self._tree_button)\n", "        self.tree.connect('button-press-event', self._tree_button)\n        import treekeys\n        treekeys.attach(self.tree)\n"),
      (A + 'mmc.py', '''        if ev.keyval == Gdk.KEY_F5:
''', '''        if ev.keyval == Gdk.KEY_Delete and not isinstance(self.get_focus(), Gtk.Entry) and self.view:
            for a in self.view.actions() or []:  # the Delete entry of the Action menu, if there is one
                if a is not SEP and len(a) > 2 and a[0].replace('_', '').startswith('Delete') and a[2] and callable(a[1]):
                    a[1]()
                    return True
        if ev.keyval == Gdk.KEY_F5:
'''),
      (A + 'mmc.py', '''        GLib.idle_add(lambda: (self.select_node(first), False)[1])
''', '''
        def start():
            self.select_node(first)
            if len(roots) == 1:                  # Windows 2000 opens a console with its first level showing
                self.tree.expand_row(Gtk.TreePath.new_first(), False)
            if self.tree.get_mapped():
                self.tree.grab_focus()           # the arrow keys work at once
            return False
        GLib.idle_add(start)
'''),
      *MENUS(A + 'mmc.py'), *MENUS('systools/rootfs/usr/lib/paneless-systools/mmc.py'))
CM = 'systools/rootfs/usr/lib/paneless-systools/cleanmgr.py'
topic('10-disk-cleanup-live-session',
      (CM, '''    def scan(self, vol, cancel):
        self.size, self.files = 0, []
        if self.disabled:
            return
''', '''    def scan(self, vol, cancel):
        self.size, self.files = 0, []
        if self.disabled:
            return
        with open('/proc/self/mountinfo') as f:      # not st_dev: on the live CD every file has another one than its folder
            mounted = {line.split()[4] for line in f}
'''),
      (CM, '''            try:
                rdev = os.lstat(root).st_dev
            except OSError:
                continue
            for dp, dns, fns in os.walk(root, followlinks=False):
''', '''            for dp, dns, fns in os.walk(root, followlinks=False):
'''),
      (CM, "                    if ls.st_dev != rdev or not (stat", "                    if p in mounted or not (stat"))
DF, SC = 'systools/rootfs/usr/lib/paneless-systools/defrag.py', 'systools/rootfs/usr/lib/paneless-systools/st_common.py'
topic('11-defragmenter-no-invented-map',
      (DF, cut('    def synthesize(self):', '    def columns(self, width):', ''), ''),
      (DF, '''        a = Analysis(v)
        self.busy = (v.letter, 'analyze')
''', '''        if v.fs not in ('ext2', 'ext3', 'ext4') and not st.MOCK:
            st.msgbox(self.parent(), 'Disk Defragmenter cannot analyze %s.\\n\\nThe %s file system does not tell where its files '
                      'are, so there is nothing to show.' % (v.name, v.fs_display), TITLE, 'info')
            return
        a = Analysis(v)
        self.busy = (v.letter, 'analyze')
'''),
      (DF, '''            if rc in (126, 127) and not st.MOCK:
                # polkit prompt dismissed / not authorized: fall back to the unprivileged estimate
                a.synthesize()
                a.raw.append('(analysis without administrator rights: display is approximate)')
            elif rc == 143:
                self._set_status_col(v.letter, 'Stopped')
                self._sel()
                return
            if not a.groups:
                a.synthesize()
''', '''            if rc == 143 or rc != 0 or not a.groups:     # never a map that was not measured
                self._set_status_col(v.letter, 'Stopped' if rc == 143 else '')
                self._sel()
                if rc not in (126, 127, 143):            # 126, 127: the password box was closed
                    st.msgbox(self.parent(), 'Disk Defragmenter could not analyze %s.\\n\\n%s'
                              % (v.name, '\\n'.join(a.raw[-4:]) or err), TITLE, 'error')
                return
'''),
      (DF, '''        if v.fs in ('ext2', 'ext3', 'ext4') or (st.MOCK and v.fs == 'ext4'):
            self.job = st.HelperJob(['analyze', v.mount], a.parse, done)
            self.job.start()
        else:
            GLib.timeout_add(900, lambda: (done(0, ''), False)[1])
''', '''        self.job = st.HelperJob(['analyze', v.mount], a.parse, done)
        self.job.start()
'''),
      (DF, '''                    a2.synthesize()
''', ''),
      (DF, '''            lines += ['', 'Note: the display is approximate (no block map was read for this volume).']
''', '''            lines += ['', 'Note: this volume was not analyzed, so the display is empty.']
        elif a is not None and a.frag_ratio:
            lines += ['', 'Note: red shows how much is fragmented, not where on the disk it is.']
'''),
      (SC, "        if mnt != '/' and any(mnt", "        if mnt != '/' and not mnt.startswith('/run/media/') and any(mnt"))
topic('12-drive-letters-same-everywhere',
      ('branding/rootfs/usr/local/lib/paneless/branding/drive-letter', '''# --- what kind of drive is it? ---
''', '''# Snap packages and the live CD's system image are squashfs files: with a letter each, a USB stick would be W: or get none.
# The EFI system partition has no letter in Windows either.
[ "${ID_FS_TYPE:-}" = squashfs ] && exit 0
[ "${ID_PART_ENTRY_TYPE:-}" = c12a7328-f81f-11d2-ba4b-00a0c93ec93b ] && exit 0

# --- what kind of drive is it? ---
'''),
      (V, '''    letters = {}
    nxt = iter('DEFGHIJKLMNOPQRSTUVWXYZ')
''', '''    letters = {}
    run = {}                                     # the letters that My Computer shows (branding/ keeps them)
    for f in glob.glob('/run/paneless-drives/?'):
        try:
            with open(f) as h:
                run['/dev/' + h.read().strip()] = os.path.basename(f)
        except OSError:
            pass
    nxt = (x for x in 'DEFGHIJKLMNOPQRSTUVWXYZ' if x not in run.values())
'''),
      (V, "            letters[c['path']] = next(nxt)\n    for b in devs:\n        if b['type'] == 'rom':\n            letters[b['path']] = next(nxt)\n",
          "            letters[c['path']] = run.get(c['path']) or next(nxt)\n    for b in devs:\n        if b['type'] == 'rom':\n            letters[b['path']] = run.get(b['path']) or next(nxt)\n"))
NB = 'systools/rootfs/usr/lib/paneless-systools/ntbackup.py'
topic('06-backup-opens-the-asked-page',
      (NB, '''    w.show_all()
    st.autotest_hook()
''', '''    w.show_all()
    w.nb.set_current_page({'backup': 1, 'restore': 2, 'schedule': 3}.get(tab, 0))      # only a page that is shown can be chosen
    st.autotest_hook()
'''))
FO = 'shell2/rootfs/usr/lib/paneless-shell2/folderoptions.py'
topic('13-folder-options-no-switches-without-effect',
      (FO, '''def thunar_title_style(full):''', '''# nothing here can do these: Linux has no NTFS compression mark, no "protected" files and no Active Desktop, and every folder
# window already runs in the one Explorer process
NOT_HERE = ('show_compressed_color', 'hide_protected', 'separate_process')


def thunar_title_style(full):'''),
      (FO, "                self.adv.add(parent, 'check', text, key=it[2])", "                self.adv.add(parent, 'check', text, key=it[2], sensitive=it[2] not in NOT_HERE)"),
      (FO, '''            0 if fo.get('general', 'active_desktop') else 1)
        p.pack_start(g, False, False, 0)
''', '''            1)
        self.r_desktop[0].set_sensitive(False)
        p.pack_start(g, False, False, 0)
'''))
topic('14-registry-editor-keys',
      (A + 'regedit.py', "        self.tree.connect('button-press-event', self._tree_button)\n", "        self.tree.connect('button-press-event', self._tree_button)\n        import treekeys\n        treekeys.attach(self.tree)\n"),
      (A + 'regedit.py', '''        self.bb.pack_start(w2kui.button('OK', self._ok), False, False, 0)
''', '''        ok = w2kui.button('OK', self._ok)
        self.bb.pack_start(ok, False, False, 0)
'''),
      (A + 'regedit.py', '''        self.body.pack_start(self.bb, False, False, 0)
        self.show_all()
''', '''        self.body.pack_start(self.bb, False, False, 0)
        ok.set_can_default(True)                 # Enter = OK
        self.set_default(ok)
        self.show_all()
'''),
      (A + 'regedit.py', '''        btns.pack_start(w2kui.button('_Find Next', lambda: (res.append(1),
                                                            d.response(Gtk.ResponseType.OK))),
                        False, False, 0)
''', '''        nxt = w2kui.button('_Find Next', lambda: (res.append(1), d.response(Gtk.ResponseType.OK)))
        btns.pack_start(nxt, False, False, 0)
'''),
      (A + 'regedit.py', '''        box.pack_start(row, True, True, 0)
        d.get_action_area().hide()
''', '''        box.pack_start(row, True, True, 0)
        nxt.set_can_default(True)                # Enter = Find Next
        d.set_default(nxt)
        d.get_action_area().hide()
'''))
SI = A + 'snap_sysinfo.py'
topic('15-system-information-real-addresses',
      (SI, cut('def _ranges(path):', 'def dma():', '''def _ranges(kind):
    """I/O ports or memory of every device. /proc/ioports and /proc/iomem show only zeros to a normal user; sysfs has the numbers."""
    import devices
    rows = set()
    for d in devices.scan():
        rows |= {(s, d.name) for t, s in d.resources if t == kind + ' Range'}
    if kind == 'I/O':                            # the old ports: keyboard, clock, timer...
        import glob
        for f in glob.glob('/sys/bus/pnp/devices/*/resources'):
            name = _read(os.path.join(os.path.dirname(f), 'firmware_node/path')).rpartition('.')[2]
            ident = _read(os.path.join(os.path.dirname(f), 'id')).split()
            for line in _read(f).splitlines():
                if line.startswith('io 0x'):
                    a, _, b = line[3:].partition('-')
                    rows.add(('%04X-%04X' % (int(a, 16), int(b, 16)), PNP.get(ident[0].upper() if ident else '', name.rstrip('_') or 'System board')))
    return [('0x%s-0x%s' % tuple(r.split('-')), n, 'OK') for r, n in sorted(rows, key=lambda x: (int(x[0].split('-')[0], 16), x))]


PNP = {'PNP0303': 'Standard 101/102-Key or Microsoft Natural PS/2 Keyboard', 'PNP0B00': 'System CMOS/real time clock',
       'PNP0501': 'Communications Port', 'PNP0400': 'Printer Port', 'PNP0C02': 'Motherboard resources', 'PNP0C01': 'System board',
       'PNP0F13': 'PS/2 Compatible Mouse', 'PNP0C04': 'Numeric data processor', 'PNP0100': 'System timer', 'PNP0800': 'System speaker'}


'''), ''),
      (SI, "lambda: _ranges('/proc/ioports')", "lambda: _ranges('I/O')"),
      (SI, "lambda: _ranges('/proc/iomem')", "lambda: _ranges('Memory')"))
topic('16-task-manager-new-task-names',
      (TM, '''class NewTaskDialog:
''', '''def windows_program(cmd):
    """calc, notepad C:/x.txt, control mouse...: the same table of names as Start > Run and cmd.  None: not a name of it."""
    import shlex
    words = cmd.replace('"', '').lower().split()
    rows = {}
    try:
        with open("/usr/share/paneless/startmenu/programs.txt", encoding="utf-8") as f:
            for line in f:
                col = line.rstrip("\\n").split("\\t")
                if len(col) > 1 and not line.startswith("#"):
                    rows.setdefault(col[0], []).append(col[1:])
    except OSError:
        return None
    for n in (2, 1):                             # "control mouse" before "control"
        name = " ".join(words[:n])
        name = name[:-4] if name.endswith(".exe") else name
        for col in rows.get(name, []) if len(words) >= n else []:
            argv = shlex.split(col[0])
            if shutil.which(argv[0]) and (len(col) < 2 or os.path.exists(col[1])):
                try:
                    return argv + shlex.split(cmd, posix=True)[n:]
                except ValueError:
                    return argv
    return None


class NewTaskDialog:
'''),
      (TM, '''        target = os.path.expanduser(argv[0])
        try:
''', '''        argv = windows_program(cmd) or argv
        target = os.path.expanduser(argv[0])
        try:
'''))
