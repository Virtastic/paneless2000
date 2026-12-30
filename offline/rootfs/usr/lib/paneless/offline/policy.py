"""The "Caching Settings" of a share, as its server tells everybody: 0 manual, 1 automatic for documents, 2 automatic for programs, 3 no caching.
Samba answers without a password; a server that does not is taken for manual, Windows' own default. No password is used for this."""
import re
import subprocess
import sys
if __name__ == '__main__':
    sys.path.insert(0, '/usr/lib/paneless-explorer')
import netpath

MANUAL, DOCUMENTS, PROGRAMS, NONE = range(4)


def of(uri):
    x = netpath.split(uri)
    if not x or re.search(r'["\\\x00-\x1f]', x[1]) or re.match(r'-', x[0]) or re.search(r'[\s"\\%]', x[0]):
        return MANUAL
    try:
        t = subprocess.run(['rpcclient', '-N', '-U', '%', x[0], '-c', 'netsharegetinfo "%s" 1005' % x[1]], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=8).stdout
    except (OSError, subprocess.SubprocessError):
        return MANUAL
    m = re.search(r'csc caching: ([0-3])', t)
    return int(m[1]) if m else MANUAL


if __name__ == '__main__':
    print(of(sys.argv[1]))
