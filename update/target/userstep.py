#!/usr/bin/python3 -I
"""At each logon: the settings of THIS account that an update of Windows brings. A value is changed only while it is still the old default.
The list comes from the update (/var/lib/paneless/update/steps.json); an account does each release once (~/.config/paneless/update-release)."""
import hashlib, json, os, shutil, subprocess, sys, xml.etree.ElementTree as ET
LIST, HOME = '/var/lib/paneless/update/steps.json', os.path.expanduser('~'); CONF = os.environ.get('XDG_CONFIG_HOME') or HOME + '/.config'
MARK, LOG = CONF + '/paneless/update-release', CONF + '/paneless/update-steps.log'


def run(*a): return subprocess.run(a, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)
def look(p):
    if os.path.islink(p): return 'link:' + os.readlink(p)
    try: return hashlib.sha256(open(p, 'rb').read()).hexdigest()
    except OSError: return '-'


def stored(ch, prop):
    """What this account itself has stored: [type, value], or None: then the new default holds without us."""
    try: e = ET.parse('%s/xfce4/xfconf/xfce-perchannel-xml/%s.xml' % (CONF, ch)).getroot()
    except (OSError, ET.ParseError): return None
    for part in prop.strip('/').split('/'):
        e = next((p for p in e.findall('property') if p.get('name') == part), None)
        if e is None: return None
    if e.get('type') == 'empty': return None
    return ['array', [[v.get('type'), v.get('value')] for v in e.findall('value')]] if e.get('type') == 'array' else [e.get('type'), e.get('value')]


def step(s, since):
    k = s['kind']
    if k == 'xfconf':
        if stored(s['channel'], s['key']) not in [o for o in s['old'] if o]: return False
        a = ['xfconf-query', '-c', s['channel'], '-p', s['key']]
        if s['new'] is None: return run(*a, '-r').returncode == 0
        vals = s['new'][1] if s['new'][0] == 'array' else [s['new']]
        if s['new'][0] == 'array': run(*a, '-r'); a.append('-a')
        return run(*a, '-n', *[x for t, v in vals for x in ('-t', t, '-s', v or '')]).returncode == 0
    if k == 'gsettings':
        from gi.repository import Gio, GLib
        src = Gio.SettingsSchemaSource.get_default().lookup(s['schema'], True)
        if not src or not src.has_key(s['key']): return False
        g = Gio.Settings.new(s['schema']); v = g.get_user_value(s['key'])
        if v is None or v.print_(False) not in s['old']: return False
        g.reset(s['key']) if s['new'] is None else g.set_value(s['key'], GLib.Variant.parse(src.get_key(s['key']).get_value_type(), s['new'])); Gio.Settings.sync(); return True
    if k == 'skel':
        p, old, now = HOME + '/' + s['path'], s['old'], None; now = look(p); was = old.get(str(since), old.get(min(old, key=int)))
        if now != was and (now == '-' or now not in old.values()): return False
        os.makedirs(os.path.dirname(p), exist_ok=True); t = p + '.w2k-tmp'
        if os.path.lexists(t): os.unlink(t)
        shutil.copy2('/etc/skel/' + s['path'], t, follow_symlinks=False); os.replace(t, p)
        if p.endswith('.desktop'): run('paneless-trust-launchers')
        return True
    if k == 'run': return subprocess.run(s['argv'], stdin=subprocess.DEVNULL, timeout=60).returncode == 0
    return False


def bad_news():
    """An update that was cut off, tried again at the start of the computer and taken back: say it once to each account."""
    f, seen = '/var/lib/paneless/update/failed', CONF + '/paneless/update-failed-seen'
    try: t = str(os.stat(f).st_mtime_ns)
    except OSError: return
    if os.path.exists(seen) and open(seen).read() == t: return
    os.makedirs(os.path.dirname(seen), exist_ok=True); open(seen, 'w').write(t)
    subprocess.Popen(['/usr/lib/paneless/update/setup', '--failed'], stdin=subprocess.DEVNULL, start_new_session=True)


def main():
    bad_news()
    try: d = json.load(open(LIST))
    except (OSError, ValueError): return
    try: mine = int(open(MARK).read())
    except (OSError, ValueError): mine = 0
    if mine == d['release']: return
    os.makedirs(os.path.dirname(MARK), exist_ok=True)
    with open(LOG, 'a') as log:
        for s in d['steps'] if mine < d['release'] else []:
            if s.get('release', d['release']) <= mine: continue
            try: r = step(s, mine or d['from'])
            except Exception as e: r = repr(e)
            print(d['release'], s['kind'], s.get('key') or s.get('path') or ' '.join(s.get('argv', [])), 'changed' if r is True else 'left alone' if r is False else r, file=log)
    with open(MARK + '.tmp', 'w') as f: f.write('%d\n' % d['release'])
    os.replace(MARK + '.tmp', MARK)


if __name__ == '__main__': main()
