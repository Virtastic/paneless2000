"""Computer Management (compmgmt.msc): the Win2K console tree over all MENT2K snap-ins."""
import mmc
import snap_devmgr
import snap_disk
import snap_events
import snap_misc
import snap_services
import snap_sysinfo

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
                    children=[systools, storage, apps], help_text=HELP)


def main():
    root = make_tree()
    win = mmc.MMCWindow('Computer Management', 'compmgmt', [root], show_tree=True,
                        size=(640, 480), help_text=HELP)
    mmc.run_console(win)
