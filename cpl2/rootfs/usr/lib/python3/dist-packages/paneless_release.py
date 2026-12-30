#!/usr/bin/python3 -I
"""What a release of this system is called on the screen. This file is the only place that knows it.

The image presents itself as Windows 2000 Service Pack 4. From release 21 on every release of ours is the next service pack: 21 = Service Pack 5.
Updates 2 to 20 were called "Update Rollup 1" to "Update Rollup 19" and keep those names (installed.json, the update files themselves).
Not for Windows programs: Wine tells them "Service Pack 4" (CSDVersion, GetVersionEx) whatever this file says.

  paneless_release.py name N      "Service Pack 5" for 21          paneless_release.py current     the service pack this computer shows"""
import re
import sys

RELFILE = '/usr/share/paneless/release'
FIRST, SHIFT, BASE = 21, 16, 4          # the first release that is a service pack; release - SHIFT = its number; what the older ones show


def name(n):
    return 'Service Pack %d' % (n - SHIFT) if n >= FIRST else 'Update Rollup %d' % (n - 1)


def release():
    """the release this computer runs, 0 when it does not say so"""
    try:
        with open(RELFILE, encoding='utf-8') as f:
            m = re.search(r'^RELEASE=(\d{1,6})$', f.read(), re.M)
    except (OSError, ValueError):
        return 0
    return int(m.group(1)) if m else 0


def number():
    n = release()
    return n - SHIFT if n >= FIRST else BASE


def service_pack():
    """for About boxes, System Properties and reports"""
    return 'Service Pack %d' % number()


if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) == 2 and a[0] == 'name' and a[1].isdigit():
        print(name(int(a[1])))
    elif a == ['current']:
        print(service_pack())
    else:
        sys.exit(__doc__)
