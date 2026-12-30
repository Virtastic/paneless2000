import sys
b=sys.argv[1]+'/'
def sub(f,pairs):
    s=open(b+f).read()
    for o,n in pairs:
        assert s.count(o)==1,(f,o[:70],s.count(o)); s=s.replace(o,n)
    open(b+f,'w').write(s)
V='explorer/rootfs/usr/lib/paneless-explorer/views.py'
sub(V,[
# slow second click + Alt/Shift double-click
('''        i = self.hit(ev.x, ev.y)
        ctrl = ev.state & Gdk.ModifierType.CONTROL_MASK
        shift = ev.state & Gdk.ModifierType.SHIFT_MASK
        if ev.type == Gdk.EventType._2BUTTON_PRESS and ev.button == 1:
            if i >= 0:
                self.emit('item-activated', self.selected() or [self.items[i]])
            return True
''','''        i = self.hit(ev.x, ev.y)
        ctrl = ev.state & Gdk.ModifierType.CONTROL_MASK
        shift = ev.state & Gdk.ModifierType.SHIFT_MASK
        self._slow_cancel()
        if ev.type == Gdk.EventType._2BUTTON_PRESS and ev.button == 1:
            if i >= 0:
                win = self.get_toplevel()
                if ev.state & Gdk.ModifierType.MOD1_MASK and hasattr(win, 'properties'):
                    win.properties()                        # Alt+double-click = Properties
                elif shift and self.items[i].is_dir and hasattr(win, 'app'):
                    win.app.open_window(self.items[i].location, explore=True)   # Shift+double-click = Explore
                else:
                    self.emit('item-activated', self.selected() or [self.items[i]])
            return True
'''),
('''    def _press_ev(self, w, ev):
        self.grab_focus()
''','''    def _slow_cancel(self):
        t, self._slow_timer = getattr(self, '_slow_timer', 0), 0
        if t:
            GLib.source_remove(t)

    def _slow_fire(self, item):
        self._slow_timer = 0
        win = self.get_toplevel()
        if self.has_focus() and self.selected() == [item] and hasattr(win, 'rename_selected'):
            win.rename_selected()
        return False

    def _press_ev(self, w, ev):
        # Win2K: a second, slower click on the name of the one selected item starts Rename
        self._slow = -1
        if ev.type == Gdk.EventType.BUTTON_PRESS and ev.button == 1 and self.has_focus() and not self.single_click and \\
                not ev.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.SHIFT_MASK | Gdk.ModifierType.MOD1_MASK):
            j = self.hit(ev.x, ev.y)
            if j >= 0 and self.sel == {j}:
                lx, ly, lw, lh = self._label_rect(j)
                if lx <= ev.x < lx + lw and ly <= ev.y < ly + lh:
                    self._slow = j
        self.grab_focus()
'''),
('''            if self.single_click and i >= 0 and i == p[2]:
                self.emit('item-activated', [self.items[i]])
''','''            if self.single_click and i >= 0 and i == p[2]:
                self.emit('item-activated', [self.items[i]])
            elif i >= 0 and i == getattr(self, '_slow', -1) == p[2]:
                self._slow_cancel()
                ms = Gtk.Settings.get_default().get_property('gtk-double-click-time')
                self._slow_timer = GLib.timeout_add(ms, self._slow_fire, self.items[i])
'''),
('''    def _key_ev(self, w, ev):
        k = ev.keyval
''','''    def _key_ev(self, w, ev):
        self._slow_cancel()
        k = ev.keyval
'''),
# drag and drop
('''        dest = self.items[target].location if target >= 0 else self.folder_uri
        if not dest or dest in (ns.MYCOMPUTER, ns.NETWORK, ns.CONTROLPANEL) or \\
                (target < 0 and Gtk.drag_get_source_widget(ctx) is self):
            Gdk.drag_status(ctx, 0, time)
            return True
        Gdk.drag_status(ctx, choose_action(ctx, dest), time)
        return True
''','''        self._drop_action = 0
        dest = self.items[target].location if target >= 0 else self.folder_uri
        if dest and dest not in (ns.MYCOMPUTER, ns.NETWORK, ns.CONTROLPANEL):
            act = choose_action(ctx, dest)
            # onto its own folder: nothing to move, but Ctrl makes a copy, Ctrl+Shift a shortcut, right-drag asks
            if act != Gdk.DragAction.MOVE or target >= 0 or Gtk.drag_get_source_widget(ctx) is not self:
                self._drop_action = act
        Gdk.drag_status(ctx, self._drop_action, time)
        return True
'''),
('''        self._pending_drop = self._drop_target
        self.drag_get_data(ctx, tgt, time)
''','''        # GTK sends drag-leave before drag-drop, so _drop_target is already cleared: look again
        i = self.hit(x, y)
        self._pending_drop = i if i >= 0 and self.items[i].is_dir and i not in self.sel else -1
        if not getattr(self, '_drop_action', 0):
            Gtk.drag_finish(ctx, False, False, time)
            return True
        self.drag_get_data(ctx, tgt, time)
'''),
('''        act = ctx.get_selected_action()
        if not uris or not dest:
''','''        act = self._drop_action
        if not uris or not dest:
'''),
# Folders tree
('''        if k == Gdk.KEY_Down:
            i = min(len(self.rows) - 1, i + 1)
        elif k == Gdk.KEY_Up:
            i = max(0, i - 1)
        elif k in (Gdk.KEY_Right, Gdk.KEY_plus, Gdk.KEY_KP_Add):
''','''        if ev.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK):
            return False
        page = max(1, int(self.get_vadjustment().get_page_size() // ROW_H) - 1)
        if k == Gdk.KEY_Down:
            i = min(len(self.rows) - 1, i + 1)
        elif k == Gdk.KEY_Up:
            i = max(0, i - 1)
        elif k == Gdk.KEY_Home:
            i = 0
        elif k == Gdk.KEY_End:
            i = len(self.rows) - 1
        elif k == Gdk.KEY_Page_Down:
            i = min(len(self.rows) - 1, i + page)
        elif k == Gdk.KEY_Page_Up:
            i = max(0, i - page)
        # keypad (or plain) + - *: expand, collapse, expand everything below; the selection stays
        elif k in (Gdk.KEY_plus, Gdk.KEY_KP_Add):
            if not n.expanded and self._has_kids(n):
                self._toggle(n)
            return True
        elif k in (Gdk.KEY_minus, Gdk.KEY_KP_Subtract):
            if n.expanded and n.depth > 0:
                self._toggle(n)
            return True
        elif k in (Gdk.KEY_asterisk, Gdk.KEY_KP_Multiply):
            self._expand_all(n)
            return True
        elif k == Gdk.KEY_Right:
'''),
('''        elif k in (Gdk.KEY_Left, Gdk.KEY_minus, Gdk.KEY_KP_Subtract):
            if n.expanded and n.depth > 0:
''','''        elif k == Gdk.KEY_Left:
            if n.expanded and n.depth > 0:
'''),
('''            elif n.parent:
                i = self.rows.index(n.parent)
        else:
            return False
        self.selected = self.rows[i]
''','''            elif n.parent:
                i = self.rows.index(n.parent)
        elif ev.string and ev.string.isprintable() and ev.string != ' ':
            # type-ahead over the visible folders
            if ev.time - getattr(self, '_ta_time', 0) > 1000:
                self._ta = ''
            self._ta_time, self._ta = ev.time, self._ta + ev.string.casefold()
            first = i + (1 if len(self._ta) == 1 else 0)
            hit = [j for j in list(range(first, len(self.rows))) + list(range(first))
                   if self.rows[j].name.casefold().startswith(self._ta)]
            if not hit:
                return True
            i = hit[0]
        else:
            return False
        self.selected = self.rows[i]
'''),
('''    def _press(self, w, ev):
        self.grab_focus()
        n = self._row_at(ev.y)
''','''    def _expand_all(self, n, limit=2000):
        """Keypad *: expand every folder below n (breadth first; symbolic links are not followed, and it stops after
        `limit` folders, since a Linux root can be far deeper than C:\\\\ ever was)."""
        todo = [n]
        while todo and limit > 0:
            m = todo.pop(0)
            if not self._has_kids(m):
                continue
            if not m.loaded:
                self._load(m)
            m.expanded = True
            limit -= 1
            for c in m.children:
                p = ns.path_of(c.uri) if c.uri else None
                if not (p and os.path.islink(p)):
                    todo.append(c)
        self._rebuild()

    def _press(self, w, ev):
        self.grab_focus()
        n = self._row_at(ev.y)
'''),
])
X='explorer/rootfs/usr/lib/paneless-explorer/explorer.py'
sub(X,[
('''        if k == Gdk.KEY_F6 and not st:
            (self.address.entry if self.view.has_focus() else self.view).grab_focus(); return True
''','''        if k == Gdk.KEY_F1 and not st:
            self.app.run_cmd(['paneless-help']); return True
'''),
('''        if in_entry:
            if k == Gdk.KEY_Escape and focus is self.address.entry:
''','''        if (k in (Gdk.KEY_F6, Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab) and (not st or shift) and
                (not in_entry or focus is self.address.entry)):
            # Tab / F6: Address bar -> Folders -> files (Shift: backwards)
            ring = [x for x in (self.address.entry, self.tree, self.view) if x.get_mapped()]
            if ring:
                j = ring.index(focus) if focus in ring else len(ring) - 1
                n = ring[(j + (-1 if shift else 1)) % len(ring)]
                n.grab_focus()
                if n is self.address.entry:
                    n.select_region(0, -1)
                elif n is self.view and not self.view.sel and self.view.items and self.view.focus < 0:
                    self.view.focus = 0
                    self.view.queue_draw()
                return True
        if in_entry:
            if k == Gdk.KEY_Escape and focus is self.address.entry:
'''),
('''        if k == Gdk.KEY_Delete and not st:
            self.delete_selected(False); return True
''','''        if (k in (Gdk.KEY_Delete, Gdk.KEY_KP_Delete) and not st) or (ctrl and k in (Gdk.KEY_d, Gdk.KEY_D)):
            self.delete_selected(False); return True
'''),
])
F='explorer/rootfs/usr/lib/paneless-explorer/fileops.py'
s=open(b+F).read()
a=s.index("class Clip:"); e=s.index("        except Exception:\n            return False\n",a)+len("        except Exception:\n            return False\n")
new='''class Clip:
    """Copied/cut files on the CLIPBOARD selection. PyGObject has no gtk_clipboard_set_with_data(), so an invisible
    widget owns the selection itself: the desktop (xfdesktop), other file managers and text boxes can paste too."""
    def __init__(self):
        self.cb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        self.cut_uris = set()
        self._uris, self._cut = [], False
        self._w = Gtk.Invisible()
        self._w.realize()
        for i, t in enumerate((GNOME_TARGET, 'text/uri-list', 'UTF8_STRING', 'text/plain;charset=utf-8', 'STRING')):
            Gtk.selection_add_target(self._w, Gdk.SELECTION_CLIPBOARD, Gdk.Atom.intern(t, False), min(i, 2))
        self._w.connect('selection-get', self._get)
        self._w.connect('selection-clear-event', self._lost)

    def _get(self, w, sel, info, time):
        if info == 0:
            sel.set(Gdk.Atom.intern(GNOME_TARGET, False), 8,
                    (('cut' if self._cut else 'copy') + '\\n' + '\\n'.join(self._uris)).encode())
        elif info == 1:
            sel.set_uris(self._uris)
        else:
            sel.set_text('\\n'.join(Gio.File.new_for_uri(u).get_path() or u for u in self._uris), -1)

    def _lost(self, w, ev):
        self._uris, self._cut, self.cut_uris = [], False, set()
        return False

    def set(self, uris, cut):
        self._uris, self._cut = list(uris), bool(cut)
        self.cut_uris = set(uris) if cut else set()
        # an empty list (after a Cut has been pasted) gives the clipboard up
        Gtk.selection_owner_set(self._w if uris else None, Gdk.SELECTION_CLIPBOARD, Gtk.get_current_event_time())

    def get(self):
        """-> (uris, cut) or ([], False)"""
        if self._uris:
            return list(self._uris), self._cut
        sd = self.cb.wait_for_contents(Gdk.Atom.intern(GNOME_TARGET, False))
        if sd is not None and sd.get_length() > 0:
            lines = sd.get_data().decode('utf-8', 'replace').strip().split('\\n')
            return [l for l in lines[1:] if l], lines[0] == 'cut'
        sd = self.cb.wait_for_contents(Gdk.Atom.intern('text/uri-list', False))
        if sd is not None:
            u = sd.get_uris()
            if u:
                return u, False
        return [], False

    def has(self):
        if self._uris:
            return True
        try:
            return self.cb.wait_is_target_available(Gdk.Atom.intern(GNOME_TARGET, False)) or \\
                self.cb.wait_is_uris_available()
        except Exception:
            return False
'''
s=s[:a]+new+s[e:]
open(b+F,'w').write(s)
sub(X,[('''    def _on_xfce(self, conn, sender, path, iface, method, params, inv):
        a = params.unpack()
''','''    def _focus_new_windows(self):
        """The desktop's commands run in this process. A window opened for one carries this process's last input time, older
        than the key or click on the desktop, so marco would leave it unfocused: activate it with the current time."""
        old = set(Gtk.Window.list_toplevels())

        def go():
            for w in Gtk.Window.list_toplevels():
                if w not in old and w.get_mapped() and w.get_window_type() == Gtk.WindowType.TOPLEVEL:
                    try:
                        from gi.repository import GdkX11
                        w.present_with_time(GdkX11.x11_get_server_time(w.get_window()))
                    except (ImportError, TypeError):
                        w.present()
            return False
        GLib.timeout_add(80, go)

    def _on_xfce(self, conn, sender, path, iface, method, params, inv):
        a = params.unpack()
        if method not in ('QueryTrash', 'CopyTo', 'CopyInto', 'MoveInto', 'LinkInto'):
            self._focus_new_windows()
''')])
sub(X,[('''        act.connect('activate', lambda *a: self.reload_options())
        self.add_action(act)
''','''        act.connect('activate', lambda *a: self.reload_options())
        self.add_action(act)
        # the desktop (deskmenu): Ctrl+Z there undoes the last file operation; its in-place renames are reported here
        act = Gio.SimpleAction.new('undo', None)
        act.connect('activate', lambda *a: self.ops.do_undo(None))
        self.add_action(act)
        act = Gio.SimpleAction.new('renamed', GLib.VariantType.new('(ss)'))
        act.connect('activate', lambda _a, v: self._desktop_renamed(*v.unpack()))
        self.add_action(act)
'''),
('''    def _focus_new_windows(self):
''','''    def _desktop_renamed(self, old, new):
        o, n = Gio.File.new_for_uri(old), Gio.File.new_for_uri(new)
        self.ops._set_undo('Undo Rename', lambda: n.move(o, Gio.FileCopyFlags.NO_FALLBACK_FOR_MOVE, None, None, None))

    def _focus_new_windows(self):
''')])
sub(X,[('''            self._focus_new_windows()
''','''            self._focus_new_windows()
        # started over D-Bus with no window of its own, this process would quit after 10 s: keep it (and its Undo) for a while
        self.hold()
        GLib.timeout_add_seconds(600, lambda: self.release() or False)
''')])
sub(X,[('''            mi.get_child().set_markup('<b>%s</b>' % GLib.markup_escape_text(label.replace('_', '')))
''','''            mi.get_child().set_markup_with_mnemonic('<b>%s</b>' % GLib.markup_escape_text(label))
''')])
sub(V,[('''        e.set_has_frame(False)
        e.set_text(self.items[i].name)
''','''        e.set_has_frame(False)
        e.set_width_chars(1)                             # or GTK makes the box 20 characters wide
        e.set_text(self.items[i].name)
'''),('''            ew = max(lw + 8, w)
''','''            ew = min(max(lw + 10, 32), w)                # Win2K: just around the name
''')])
sub(X,[('''        m.show_all()
        m.attach_to_widget(self.tree, None)
        m.popup_at_pointer(ev)

    def _fill_sendto''','''        m.show_all()
        m.attach_to_widget(self.tree, None)
        if ev is not None:
            m.popup_at_pointer(ev)
        else:                                            # Menu key, Shift+F10: under the selected folder
            r = Gdk.Rectangle()
            r.x, r.y, r.width, r.height = self.tree.selected_rect()
            m.popup_at_rect(self.tree.get_bin_window(), r, Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST, None)

    def _fill_sendto''')])
s=open(b+V).read(); a=s.index('class FolderTree'); i=s.index('    def _key(self, w, ev):\n        if not self.rows:\n            return False\n        k = ev.keyval\n',a)
s=s[:i]+'''    def selected_rect(self):
        i = self.rows.index(self.selected) if self.selected in self.rows else 0
        return 24, 2 + i * ROW_H, 1, ROW_H

    def _key(self, w, ev):
        if not self.rows:
            return False
        k = ev.keyval
        if (k == Gdk.KEY_Menu or (k == Gdk.KEY_F10 and ev.state & Gdk.ModifierType.SHIFT_MASK)) and self.selected is not None:
            self.emit('context-menu', None, ns.norm_uri(self.selected.uri))
            return True
'''+s[i+len('    def _key(self, w, ev):\n        if not self.rows:\n            return False\n        k = ev.keyval\n'):]
open(b+V,'w').write(s)
