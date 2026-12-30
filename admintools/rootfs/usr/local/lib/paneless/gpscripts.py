#!/usr/bin/python3 -I
"""The scripts and programs of Group Policy (gpedit.msc).

  gpscripts.py startup | shutdown     as the computer (root), from paneless-startup-scripts.service and paneless-shutdown-scripts.service
  gpscripts.py logon | logoff         as the user who logs on or off, never with more rights: hosted by policywatch.py and called by paneless-shutdown

Scripts lie in /etc/paneless/GroupPolicy, where only an administrator can put them (paneless-admintools-helper scripts-set). One that belongs to
somebody else, or that others may write to, is not run. Our Command Prompt runs them, without a window, one after the other. All of them together get the time of
"Maximum wait time for Group Policy scripts" (600 seconds; 0 = no limit, but only at logon and logoff: a script can never keep the computer from
starting or from turning off). What is still running then is ended, and the event log says so."""
import json
import os
import signal
import stat
import subprocess
import sys
import time

import paneless_policy

TOP = '/etc/paneless/GroupPolicy/'
HALF = {'startup': 'Machine', 'shutdown': 'Machine', 'logon': 'User', 'logoff': 'User'}
CMD = '/usr/local/lib/paneless/cmd/cmdlang'
LIMIT = 600


def log(text):
    subprocess.run(['logger', '-t', 'Userenv', '--', text], check=False)


def own(path):
    """root's, and nobody else may write to it"""
    s = os.lstat(path)
    return s.st_uid == 0 and not stat.S_ISLNK(s.st_mode) and not s.st_mode & 0o022


def scripts(kind):
    try:
        with open(TOP + 'scripts.json', encoding='utf-8') as f:
            rows = json.load(f).get(kind.capitalize(), [])
        return [(a, b) for a, b in rows if isinstance(a, str) and isinstance(b, str) and '/' not in a]
    except (OSError, ValueError, TypeError, AttributeError):
        return []


def run(kind):
    rows, folder = scripts(kind), '%s%s/Scripts/%s/' % (TOP, HALF[kind], kind.capitalize())
    if not rows:
        return
    limit = paneless_policy.number('MaxGPOScriptWait', 0, 32000)
    limit = LIMIT if limit is None else limit
    if HALF[kind] == 'Machine':
        limit = min(limit or LIMIT, LIMIT)
        os.environ.update(HOME='/root', USER='root', LOGNAME='root', PATH='/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin')
    end = time.monotonic() + limit if limit else None
    for name, args in rows:
        path = folder + name
        try:
            if not all(own(p) for p in (TOP + 'scripts.json', TOP, folder, path)):
                log('The %s script %s was not run: others than an administrator could have changed it.' % (kind, name))
                continue
            words = split(args)
            argv = [CMD, '--run', path] + words if not name.lower().endswith('.exe') else [CMD, '/d', '/c', 'start "" /wait "%s" %s' % (path, args)]
            p = subprocess.Popen(argv, cwd=os.environ.get('HOME', '/'), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                 start_new_session=True)
        except OSError as e:
            log('The %s script %s could not be run: %s' % (kind, name, e.strerror))
            continue
        try:
            rc = p.wait(None if end is None else max(0.1, end - time.monotonic()))
            log('The %s script %s was run (%d).' % (kind, name, rc))
        except subprocess.TimeoutExpired:
            for sig in (signal.SIGTERM, signal.SIGKILL):
                try:
                    os.killpg(p.pid, sig)
                    p.wait(3)
                    break
                except subprocess.TimeoutExpired:
                    pass
                except ProcessLookupError:
                    break
            log('The %s script %s was stopped: the scripts had taken %d seconds.' % (kind, name, limit))
            return


def split(text):
    """words of a Windows command line: only the quotation mark is special"""
    out, cur, quoted, there = [], '', False, False
    for c in text:
        if c == '"':
            quoted, there = not quoted, True
        elif c.isspace() and not quoted:
            out += [cur] if there else []
            cur, there = '', False
        else:
            cur, there = cur + c, True
    return out + [cur] if there else out


def programs():
    """Run these programs at user logon: the computer's and the user's list, as typed into Run"""
    lst = []
    for d, n in ((paneless_policy.load(paneless_policy.FILE), 'M:Run.list'), (paneless_policy.load(paneless_policy.FILE), 'Run.list'),
                 (paneless_policy.load(paneless_policy.own_file()), 'Run.list')):
        v = d.get(n)
        lst += [x for x in v if x and x not in lst] if isinstance(v, list) else []
    for x in lst:
        subprocess.Popen([CMD, '/d', '/c', 'start "" ' + x], cwd=os.path.expanduser('~'), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)


if __name__ == '__main__':
    what = sys.argv[1] if len(sys.argv) == 2 else ''
    if what not in HALF or (HALF[what] == 'Machine') != (os.getuid() == 0):
        sys.exit(__doc__)
    if what == 'logon':
        programs()
    run(what)
