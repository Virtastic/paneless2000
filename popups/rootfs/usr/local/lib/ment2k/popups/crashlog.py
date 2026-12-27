"""Dr. Watson's log of the programs that crashed: written by crashwatch.py, shown by drwtsn32 (admintools/drwtsn32.py)."""
import json
import os
import pwd
import re
import time
import ment2k_release

LOG = os.path.join(os.environ.get('XDG_DATA_HOME') or os.path.expanduser('~/.local/share'), 'ment2k', 'drwtsn32.log')
CONF = os.path.join(os.environ.get('XDG_CONFIG_HOME') or os.path.expanduser('~/.config'), 'ment2k', 'drwtsn32.json')
START = 'Application exception occurred:\n        App: '
CODES = {4: 'c000001d (illegal instruction)', 5: '80000003 (hard coded breakpoint)', 6: '40000015 (application exit)', 7: '80000002 (datatype misalignment)',
         8: 'c0000094 (divide by zero)', 11: 'c0000005 (access violation)', 31: 'c000001c (invalid system service)'}


def options():
    out = {'save': 10, 'append': True, 'visual': True}
    try:
        with open(CONF, encoding='utf-8') as f:
            got = json.load(f)
        for k, v in out.items():
            if isinstance(got.get(k), type(v)):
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
    with open(LOG + '.new', 'w', encoding='utf-8', newline='\r\n') as f:
        f.write('\nMicrosoft (R) Windows 2000 (TM) Version 5.00 DrWtsn32\nCopyright (C) 1985-1999 Microsoft Corp. All rights reserved.\n\n')
        f.write('\n'.join(START + e for e in items))
    os.replace(LOG + '.new', LOG)


def clear():
    try:
        os.unlink(LOG)
    except OSError:
        pass


def add(prog, pid, signal):
    """One more error; the log keeps as many as the options say"""
    c, now = options(), time.localtime()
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
        'Uniprocessor', 'Multiprocessor' if n > 1 else 'Uniprocessor') % ment2k_release.number()
    save(((entries() if c['append'] else []) + [text])[-c['save']:])
