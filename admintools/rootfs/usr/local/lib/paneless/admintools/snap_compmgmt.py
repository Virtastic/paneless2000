"""Computer Management (compmgmt.msc): the Win2K console tree over all PANELESS snap-ins."""
import subprocess

import mmc
import snap_devmgr
import snap_disk
import snap_events
import snap_misc
import snap_services
import snap_sysinfo
import snap_wmi
import w2kui

HELP = ('Computer Management\n\nManages disks and provides access to other tools to manage '
        'local computers.')


def make_tree():
    systools = mmc.Node('System Tools', 'systools', children=[
        snap_events.make_node(), snap_sysinfo.make_node(), snap_misc.perflogs_node(),
        snap_misc.shares_node(), snap_devmgr.make_node(), snap_misc.users_node()],
        help_text=HELP)
    storage = mmc.Node('Storage', 'storage', children=[
        snap_disk.make_node(), snap_misc.defrag_node(), snap_misc.logical_node(),
        snap_misc.removable_node()], help_text=HELP)
    apps = mmc.Node('Services and Applications', 'svcapps', children=[
        snap_wmi.make_node(), snap_services.make_node(), snap_misc.indexing_node()], help_text=HELP)
    return mmc.Node('Computer Management (Local)', 'compmgmt',
                    children=[systools, storage, apps], view=RootView, help_text=HELP)


def refused(win, name):
    """mycomput.dll 253: only this computer can be managed"""
    import selcomp
    w2kui.msgbox(win, "Computer \\\\%s cannot be managed. %s\nChoose 'Connect to another computer' from the Action menu to manage a different computer."
                 % (name.upper(), selcomp.why(name, win)), 'Computer Management', 'error')


class RootView(mmc.ChildrenView):
    def scope_properties(self):
        self.properties()

    def has_properties(self):
        return self.node.icon == 'compmgmt'

    def can_properties(self):
        return True

    def properties(self):
        far = getattr(self.node, 'far', None)
        if far:
            import farpc
            farpc.properties(self.win, far)
        else:
            subprocess.Popen(['paneless-cpl2', 'system'], start_new_session=True)

    def actions(self):
        items = super().actions()
        if self.win.on_line() or self.node.parent is not None and self.node.parent.icon == 'compmgmt':
            return items
        import sendmsg
        import w2kmsg
        first = [('_Connect to another computer ...', self.connect_to, True)]
        return first + [mmc.SEP, ('All Tas_ks', first + [sendmsg.item(self.win, lambda: [getattr(self.node, 'far', None) or w2kmsg.computer()])], True)] + items

    def connect_to(self):
        import selcomp
        name = selcomp.browse(self.win)
        if not name:
            return
        far = None if selcomp.is_local(name) else name.upper()
        if far and not selcomp.found(name, self.win):
            return refused(self.win, name)
        manage(self.win, self.node, far)


def manage(win, node, far):
    """This computer (far = None) or another one: of that there are only its Properties, with Shut Down, and messages to it"""
    if not hasattr(node, 'own'):
        node.own = node.children()
    node.far, node._children = far, [] if far else node.own
    node.title = 'Computer Management (%s)' % (far or 'Local')
    it = win._find_iter(node)
    if it is not None:
        while win.treestore.iter_children(it) is not None:
            win.treestore.remove(win.treestore.iter_children(it))
        win.treestore[it][1] = node.title
        for c in node.children():
            win._add_tree_node(it, c)
        win.tree.expand_row(win.treestore.get_path(it), False)
    win.history, win.hpos = [], -1
    win._show(node)


def main():
    root = make_tree()
    win = mmc.MMCWindow('Computer Management', 'compmgmt', [root], show_tree=True,
                        size=(640, 480), help_text=HELP)
    mmc.run_console(win)
