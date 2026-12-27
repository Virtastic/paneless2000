"""Computer Management (compmgmt.msc): the Win2K console tree over all MENT2K snap-ins."""
import mmc
import snap_devmgr
import snap_disk
import snap_events
import snap_misc
import snap_services
import snap_sysinfo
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
        snap_services.make_node(), snap_misc.indexing_node()], help_text=HELP)
    return mmc.Node('Computer Management (Local)', 'compmgmt',
                    children=[systools, storage, apps], view=RootView, help_text=HELP)


def refused(win, name):
    """mycomput.dll 253: only this computer can be managed"""
    import selcomp
    w2kui.msgbox(win, "Computer \\\\%s cannot be managed. %s\nChoose 'Connect to another computer' from the Action menu to manage a different computer."
                 % (name.upper(), selcomp.why(name, win)), 'Computer Management', 'error')


class RootView(mmc.ChildrenView):
    def actions(self):
        items = super().actions()
        if self.win.on_line() or self.node.parent is not None and self.node.parent.icon == 'compmgmt':
            return items
        return [('_Connect to another computer ...', self.connect_to, True)] + items

    def connect_to(self):
        import selcomp
        name = selcomp.browse(self.win)
        if name and not selcomp.is_local(name):
            refused(self.win, name)


def main():
    root = make_tree()
    win = mmc.MMCWindow('Computer Management', 'compmgmt', [root], show_tree=True,
                        size=(640, 480), help_text=HELP)
    mmc.run_console(win)
