"""Dr. Watson's log of the programs that crashed: written by crashwatch.py, shown by drwtsn32 (admintools/drwtsn32.py).

  crashlog.py collect PROGRAM PID SIGNAL    waits for the memory dump, writes the log (registers, instructions, stack: crashstack.py in gdb)
                                            and keeps the dump as one file for its owner, if the options say so
Without systemd-coredump and gdb the log has only the first two parts.
"""
import fcntl
import glob
import json
import os
import pwd
import re
import shutil
import subprocess
import sys
import tempfile
import time

if __name__ == '__main__':
    sys.path.insert(0, '/usr/lib/python3/dist-packages')
import paneless_release

LOG = os.path.join(os.environ.get('XDG_DATA_HOME') or os.path.expanduser('~/.local/share'), 'paneless', 'drwtsn32.log')
CONF = os.path.join(os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config'), 'paneless', 'drwtsn32.json')
DUMP = os.path.join(os.path.dirname(LOG), 'user.dmp')
CORES = '/var/lib/systemd/coredump'
LARGEST = 512 << 20                     # as ProcessSizeMax in coredump.conf.d/60-paneless.conf
START = 'Application exception occurred:\n        App: '
CODES = {4: 'c000001d (illegal instruction)', 5: '80000003 (hard coded breakpoint)', 6: '40000015 (application exit)', 7: '80000002 (datatype misalignment)',
         8: 'c0000094 (divide by zero)', 11: 'c0000005 (access violation)', 31: 'c000001c (invalid system service)'}


def options():
    out = {'save': 10, 'append': True, 'visual': True, 'lines': 10, 'threads': True, 'dump': True, 'path': DUMP}
    try:
        with open(CONF, encoding='utf-8') as f:
            got = json.load(f)
        for k, v in out.items():
            if type(got.get(k)) is type(v):
                out[k] = got[k]
    except (OSError, ValueError, AttributeError):
        pass
    return out


def entries():
    """The errors, oldest first: the text after "App: " """
    try:
        with open(LOG, encoding='utf-8', errors='replace', newline=None) as f:
            return [e.rstrip('\n') + '\n' for e in f.read().split(START)[1:]]
    except OSError:
        return []


def when(entry):
    m = re.search(r'When: (\S+) @ (\S+?)(?:\.\d+)?$', entry, re.M)
    return '%s %s' % m.groups() if m else ''


def save(items):
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    with open(os.open(LOG + '.new', os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), 'w', encoding='utf-8', newline='\r\n') as f:
        f.write('\nMicrosoft (R) Windows 2000 (TM) Version 5.00 DrWtsn32\nCopyright (C) 1985-1999 Microsoft Corp. All rights reserved.\n\n')
        f.write('\n'.join(START + e for e in items))
    os.replace(LOG + '.new', LOG)


def clear():
    try:
        os.unlink(LOG)
    except OSError:
        pass


def can_dump():
    return os.path.exists('/usr/lib/systemd/systemd-coredump') and bool(shutil.which('gdb')) and bool(shutil.which('zstd'))


def core_of(pid, wait=40):
    """the dump of this process that systemd-coredump made: only its owner can read it"""
    with open('/proc/sys/kernel/random/boot_id', encoding='ascii') as f:
        boot = f.read().strip().replace('-', '')
    end = time.monotonic() + wait
    while time.monotonic() < end:
        hit = [f for f in glob.glob('%s/core.*.%d.%s.%d.*' % (CORES, os.getuid(), boot, pid)) if os.access(f, os.R_OK)]
        if hit:
            return max(hit, key=os.path.getmtime)
        time.sleep(.5)
    return None


def unpack(core, to):
    """at most LARGEST bytes, for the owner alone -> False if it is larger or the disk is too full"""
    size, fd = 0, os.open(to, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as out:
        p = subprocess.Popen(['zstd', '-dcq', '--', core], stdout=subprocess.PIPE) if core.endswith('.zst') else None
        src = p.stdout if p else open(core, 'rb')
        with src:
            while part := src.read(1 << 20):
                size += len(part)
                if size > LARGEST or shutil.disk_usage(os.path.dirname(to)).free < 500 << 20:
                    if p:
                        p.kill()
                    break
                out.write(part)
    return not (p and p.wait()) and size <= LARGEST


def collect(prog, pid, signal):
    c, more, now = options(), '', time.localtime()
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    lock = open(os.open(LOG + '.lock', os.O_WRONLY | os.O_CREAT, 0o600), 'w')
    fcntl.flock(lock, fcntl.LOCK_EX)                    # one after the other: two that failed together both get into the log
    core = core_of(int(pid)) if can_dump() else None
    if core:
        with tempfile.TemporaryDirectory(prefix='.drwtsn32-', dir=os.path.dirname(LOG)) as d:
            raw = os.path.join(d, 'user.dmp')
            if unpack(core, raw):
                try:
                    exe = os.getxattr(core, 'user.coredump.exe').decode()
                except OSError:
                    exe = ''
                env = {k: v for k, v in os.environ.items() if k in ('HOME', 'PATH', 'LANG')}
                env.update(W2K_LINES=str(c['lines']), W2K_ALL='01'[c['threads']], DEBUGINFOD_URLS='')
                try:
                    p = subprocess.run(['nice', 'gdb', '-batch', '-nx', '-iex', 'set auto-load off', '-iex', 'set debuginfod enabled off'] + ([exe] if exe else []) +
                                       ['-c', raw, '-x', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'crashstack.py')],
                                       stdin=subprocess.DEVNULL, capture_output=True, text=True, errors='replace', env=env, cwd=d, timeout=90)
                    i = p.stdout.find('*----> Module List')
                    more = p.stdout[i:i + (1 << 20)] if i >= 0 else ''
                except (OSError, subprocess.SubprocessError):
                    pass
                if c['dump']:
                    try:
                        os.replace(raw, c['path'])
                    except OSError:                   # another drive
                        try:
                            shutil.copyfile(raw, c['path'] + '.new', follow_symlinks=False)
                            os.chmod(c['path'] + '.new', 0o600)
                            os.replace(c['path'] + '.new', c['path'])
                        except OSError:
                            pass
    add(prog, pid, signal, more, now)


def add(prog, pid, signal, more='', now=None):
    """One more error; the log keeps as many as the options say"""
    c, now = options(), now or time.localtime()
    cpu, n = '', 0
    try:
        with open('/proc/cpuinfo', encoding='utf-8') as f:
            info = f.read()
        n = len(re.findall(r'^processor', info, re.M))
        g = lambda k: (re.findall(r'^%s\s*: (.*)$' % k, info, re.M) or ['?'])[0]
        cpu = 'x86 Family %s Model %s Stepping %s' % (g('cpu family'), g('model'), g('stepping'))
    except OSError:
        pass
    text = '%s (pid=%s)\n        When: %d/%d/%d @ %s\n        Exception number: %s\n\n' % (
        prog, pid, now.tm_mon, now.tm_mday, now.tm_year, time.strftime('%H:%M:%S', now), CODES.get(signal, 'unknown'))
    text += '*----> System Information <----*\n        Computer Name: %s\n        User Name: %s\n        Number of Processors: %d\n        Processor Type: %s\n' % (
        os.uname().nodename.split('.')[0].upper(), pwd.getpwuid(os.getuid()).pw_name, n, cpu)
    text += '        Windows 2000 Version: 5.0\n        Current Build: 2195\n        Service Pack: %d\n        Current Type: Uniprocessor Free\n'.replace(
        'Uniprocessor', 'Multiprocessor' if n > 1 else 'Uniprocessor') % paneless_release.number()
    text += '\n' + more if more else ''
    save(((entries() if c['append'] else []) + [text])[-c['save']:])


if __name__ == '__main__' and len(sys.argv) == 5 and sys.argv[1] == 'collect' and sys.argv[3].isdigit() and sys.argv[4].isdigit():
    collect(sys.argv[2], sys.argv[3], int(sys.argv[4]))
