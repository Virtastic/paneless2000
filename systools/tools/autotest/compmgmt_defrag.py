for w in Gtk.Window.list_toplevels():
    if hasattr(w, 'roots'):
        root = w.roots[0]
        storage = root.children()[1]
        node = [n for n in storage.children() if n.title == 'Disk Defragmenter'][0]
        w.select_node(node)
        GLib.timeout_add(800, lambda w=w: (w.view.panel.analyze(), False)[1])
