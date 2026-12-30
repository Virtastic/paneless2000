#!/usr/bin/python3
"""secedit.exe: the security templates of the Security Templates console from the command prompt (snap_sectmpl does the work).

  secedit.py /validate FILE | /export | /analyze | /configure [/DB FILE] [/CFG FILE] [/overwrite] [/areas ...] [/log FILE] [/verbose] [/quiet]

Files come as paths of this system: cmd has translated them.  /configure asks for an administrator's password, once, and sets everything or nothing."""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gi  # noqa: E402

gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
import snap_sectmpl as t  # noqa: E402

AREAS = {'SECURITYPOLICY': ('System Access', 'Event Audit', 'Registry Values'), 'USER_RIGHTS': ('Privilege Rights',), 'GROUP_MGMT': (), 'REGKEYS': (),
         'FILESTORE': (), 'SERVICES': ()}


class Wrong(Exception):
    pass


def options(args):
    """-> (command, {'db': path ...}, areas or None)"""
    o, areas, i = {}, None, 1
    while i < len(args):
        k = args[i].lower()
        if k in ('/db', '/cfg', '/log'):
            if i + 1 >= len(args) or args[i + 1].startswith('/') and args[i + 1].count('/') == 1 and args[i + 1].lower() in ('/db', '/cfg', '/log', '/quiet'):
                raise Wrong('usage')
            o[k[1:]] = args[i + 1]
            i += 1
        elif k == '/areas':
            areas = []
            while i + 1 < len(args) and args[i + 1].upper() in AREAS:
                areas.append(args[i + 1].upper())
                i += 1
            if not areas:
                raise Wrong('usage')
        elif k in ('/overwrite', '/verbose', '/quiet', '/mergedpolicy'):
            o[k[1:]] = True
        elif args[0].lower() == '/validate' and 'cfg' not in o:
            o['cfg'] = args[i]
        else:
            raise Wrong('usage')
        i += 1
    return args[0].lower(), o, areas


def template(path):
    try:
        return t.read_inf(path)
    except (OSError, ValueError):
        raise Wrong("Can't open the template.") from None


def base(o):
    """the database: what is in it, with the template of /CFG laid over it or in its place"""
    if 'db' not in o:
        raise Wrong('The /DB FileName must be provided. See help for the usage on /DB.')
    inf = None
    if os.path.exists(o['db']):
        try:
            with open(o['db'], encoding='utf-8') as f:
                inf = t.Inf(json.load(f)['template'])
        except (OSError, ValueError, KeyError, TypeError):
            raise Wrong('The database is not a valid security database.') from None
    if 'cfg' in o:
        new = template(o['cfg'])
        if inf is None or o.get('overwrite'):
            inf = new
        else:
            for items, _f in t.LISTS.values():
                for i in items:
                    if i.read(new) is not None:
                        i.write(inf, i.read(new))
    if inf is None:
        raise Wrong("Can't open the template.")
    return inf


def only(inf, areas):
    """a copy of the template with these areas"""
    out = t.Inf(inf.text())
    if areas is not None:
        keep = {s.lower() for a in areas for s in AREAS[a]}
        out.sections = [s for s in out.sections if s[0].lower() in keep]
    return out


def keep(path, inf, found=None, done=0, configured=0, log=''):
    t.write_file(path, json.dumps({'template': inf.text(), 'found': found or {}, 'done': done, 'configured': configured, 'log': log}, indent=1))


def compare(inf):
    """(what the computer has, the log's text, how many differ)"""
    found, wrong = {}, 0
    lines = ['-' * 43, t.region.full(), '----Analysis engine is initialized successfully.----', '', '----Reading Configuration info...', '', '----Analyze Security Policy...']
    for title, (items, now) in t.LISTS.items():
        found.update({p.name: p.value for p in now() if p.value is not None})
        lines.append('\tAnalyze %s.' % title.lower())
        for i in items:
            v = i.read(inf)
            if v is not None and not t.same(i, v, found.get(i.name)):
                lines.append('\t\tMismatch       - %s.' % i.name)
                wrong += 1
        lines.append('')
    lines += ['----Event Log, Restricted Groups, System Services, Registry and File System are not analyzed.', '', '----Un-initialize analysis engine...']
    return found, '\n'.join(lines) + '\n', wrong


def main(args):
    say = print
    try:
        what, o, areas = options(args)
        if o.get('quiet'):
            say = lambda *_a: None                                            # noqa: E731
        if what == '/validate':
            if 'cfg' not in o:
                raise Wrong('usage')
            template(o['cfg'])
            say('Template %s is validated' % os.environ.get('PANELESS_SECEDIT_NAME', os.path.basename(o['cfg'])))
            return 0
        if what == '/export':
            if 'cfg' not in o:
                raise Wrong("Can't open the template.")
            inf = base({'db': o['db']}) if 'db' in o else t.fresh()
            t.write_file(o['cfg'], only(inf, areas).text())
            log = ''
        elif what == '/analyze':
            inf = base(o)
            found, log, _n = compare(inf)
            keep(o['db'], inf, found, time.time(), log=log)
        elif what == '/configure':
            inf = base(o)
            done, err, log, left = t.set_computer(only(inf, areas))
            if not done and not err:                                          # the question for the password was closed
                raise Wrong('Task is completed with error.\nAccess is denied.')
            keep(o['db'], inf, configured=time.time() if done else 0, log=log)
            if not done:
                raise Wrong('Task is completed with error.\n' + err)
            if left:
                say('Not Configured:\n' + '\n'.join('  ' + n for n in left))
        else:
            raise Wrong('usage')
        if 'log' in o and log:
            with open(o['log'], 'a', encoding='utf-8') as f:
                f.write(log)
        if o.get('verbose') and log:
            say(log)
        say('Task is completed successfully.')
        return 0
    except Wrong as e:
        if str(e) == 'usage':
            return 87
        print(e, file=sys.stderr)
    except PermissionError:
        print('Task is completed with error.\nAccess is denied.', file=sys.stderr)
    except OSError as e:
        print('Task is completed with error.\n%s' % e.strerror, file=sys.stderr)
    return 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
