"""Incoming Connections as every program of the desktop sees it: what the owner set (/etc/paneless/incoming.json), who is connected now
(/run/paneless-ras), and the way to change it: paneless-ras-helper, which asks for the password every time.  No toolkit in here."""
import json
import os
import subprocess

CONF, RUN = '/etc/paneless/incoming.json', '/run/paneless-ras'
HELPER = '/usr/local/libexec/paneless-ras-helper'
NAME = 'Incoming Connections'
IN = 'in:'                                                    # what stands for the uuid of a caller: in:INTERFACE


def installed():
    """can this computer let callers in? The parts come with Ubuntu's packages"""
    return os.path.exists(HELPER) and all(any(os.access(d + n, os.X_OK) for d in ('/usr/sbin/', '/usr/bin/')) for n in ('xl2tpd', 'swanctl', 'ipsec', 'pppd'))


def _json(path):
    try:
        with open(path) as f:
            d = json.load(f)
        return d if isinstance(d, dict) else None
    except (OSError, ValueError):
        return None


def config():
    """None: there is no Incoming Connections icon"""
    d = _json(CONF)
    return d if d and isinstance(d.get('users'), list) and isinstance(d.get('name'), str) else None


def callers():
    out = []
    try:
        names = sorted(n for n in os.listdir(RUN + '/callers') if n.endswith('.json'))
    except OSError:
        return out
    for n in names:
        d = _json(os.path.join(RUN, 'callers', n))
        if d and os.path.isdir('/sys/class/net/' + os.path.basename(str(d.get('iface') or '-'))):
            out.append(d)
    return out


def trouble():
    """why nobody can call although the icon is there, or '' """
    d = _json(RUN + '/state.json')
    return str(d.get('why') or '') if d and not d.get('listening') else ''


def helper(req):
    """(0 or the error number, answer or error text). 126 and 127: the password question was closed. Call it outside the main loop's thread."""
    if os.environ.get('PANELESS_CPL_DRYRUN'):
        print('would run', HELPER, {k: v for k, v in req.items() if k not in ('passwords', 'key', 'private')}, flush=True)
        return 0, {}
    try:
        p = subprocess.run(['pkexec', HELPER], input=json.dumps(req), capture_output=True, text=True, timeout=600)
    except (OSError, subprocess.SubprocessError) as e:
        return 1, str(e)
    if p.returncode:
        return p.returncode, p.stderr.strip()[-300:]
    try:
        return 0, json.loads(p.stdout or '{}')
    except ValueError:
        return 0, {}
