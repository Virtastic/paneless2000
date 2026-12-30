"""Test: Local Area Connection Status for a connected wired adapter whose driver reports no speed
(virtio: NM speed 0, sysfs speed -1). Mock backend with the Ethernet adapter forced to connected and its
speed taken from nm_backend.link_speed_kbit() for a NIC without a sysfs speed."""
import os, sys, time
os.environ['PANELESS_NET_MOCK'] = '1'
sys.path.insert(0, os.environ.get('PANELESS_NET_LIB', '/usr/lib/paneless/network'))
from panelessnet import nm_backend, app
orig = nm_backend.MockBackend.adapters
def adapters(self):
    res = orig(self)
    for a in res:
        if a.kind == 'ethernet':
            a.state, a.since, a.uuid = 'connected', time.time() - 3 * 3600 - 754, 'mock-eth'
            a.speed_kbit = 0 * 1000 or (nm_backend.link_speed_kbit('virtio-test0')
                                        if hasattr(nm_backend, 'link_speed_kbit') else 0)
    return res
nm_backend.MockBackend.adapters = adapters
sys.argv = ['paneless-netstatus', sys.argv[1] if len(sys.argv) > 1 else 'enx00e04c680001']
sys.exit(app.main_tool('status'))
