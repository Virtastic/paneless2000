#!/usr/bin/python3
"""names.py [--tree] [--sec N] [--all | --now [PROGRAM...] | "COMMAND"...]: walk the accessibility tree of our windows and list every control that a screen reader
could not name. Run in the logged-on session (asowner "python3 names.py ...") of a throw-away test machine.
  "COMMAND"  starts it, waits for its windows, walks them, ends it again     --all   the same with every program of Start > Run, applet and shortcut
  --now      walks what is open already (the shell: taskbar, tray, desktop, Start menu); names of programs (as the tree has them) limit it
  --tree     prints every control with role, name, states and value, not only the faults
Output: "program | window | path | role | why".  Exit code = number of controls without a name (at most 99)."""
import os, re, subprocess, sys, time
os.environ['NO_AT_BRIDGE'] = '1'
import gi
gi.require_version('Atspi', '2.0')
from gi.repository import Atspi, GLib

R, ST = Atspi.Role, Atspi.StateType
# these must have a name (or a label that points at them, or a description)
CONTROL = {R.PUSH_BUTTON, R.TOGGLE_BUTTON, R.CHECK_BOX, R.RADIO_BUTTON, R.MENU, R.MENU_ITEM, R.CHECK_MENU_ITEM, R.RADIO_MENU_ITEM, R.TEXT, R.ENTRY, R.PASSWORD_TEXT,
           R.COMBO_BOX, R.SLIDER, R.SPIN_BUTTON, R.PAGE_TAB, R.LINK, R.ICON, R.LIST_ITEM, R.TREE_ITEM, R.TABLE_COLUMN_HEADER, R.DIAL, R.CANVAS, R.DRAWING_AREA, R.UNKNOWN}
LISTS = {R.TABLE, R.TREE_TABLE, R.TREE, R.LIST, R.LAYERED_PANE, R.ICON}
SKIP = re.compile(r'hibernate|suspend|logon-cover|greeter|setup-backdrop|session-setup|shutdown|logoff|logout|end-session|end_session|powerbutton|lock|security|poweroff|reboot|'
                  r'games-install|install-games|screensav|setup-wizard|\.scr|sysprep|panel-desktop-handler')


def kids(a, most=400):
    try:
        for i in range(min(a.get_child_count(), most)):
            c = a.get_child_at_index(i)
            if c is not None:
                yield c
    except GLib.Error:
        return


def label(a):
    n = (a.get_name() or '').strip() or (a.get_description() or '').strip()
    if not n:
        for r in a.get_relation_set() or ():
            if r.get_relation_type() == Atspi.RelationType.LABELLED_BY:
                n = r.get_target(0).get_name() or ''
    return n


def line(a):
    s = a.get_state_set()
    on = [k.lower() for k in ('FOCUSED', 'FOCUSABLE', 'CHECKED', 'PRESSED', 'SELECTED', 'EXPANDED') if s.contains(getattr(ST, k))]
    if not s.contains(ST.SENSITIVE):
        on.append('unavailable')
    v = ''
    if a.get_value_iface():
        v = ' = %g' % Atspi.Value.get_current_value(a)
    return "%s '%s'%s %s" % (a.get_role_name(), label(a), v, ','.join(on))


def walk(a, app, win, path, out, tree, depth=0, count=None):
    if depth > 30 or count[0] > 3000:
        return
    count[0] += 1
    try:
        role, s = a.get_role(), a.get_state_set()
        if not s.contains(ST.SHOWING) and depth:
            return
        name = label(a)
        here = path + '/' + (name[:30] or a.get_role_name())
        if tree:
            print('  ' * depth + line(a))
        why = ''
        if role == R.ICON and depth and (path.rsplit('/', 1)[-1] not in ('', 'filler', 'panel', 'frame')):
            name = name or path.rsplit('/', 1)[-1]
        if role == R.ICON and not (s.contains(ST.FOCUSABLE) or s.contains(ST.SELECTABLE)):      # a picture beside a text (GtkImage), no control
            name = name or 'picture'
        if role == R.TABLE_COLUMN_HEADER and not name:      # the empty end of a row of headings, in Windows' own lists too
            name = 'end of the headings'
        if role in CONTROL and not name:
            why = 'no name'
            t = a.get_text_iface() if role in (R.TEXT,) else None
            if role in (R.DRAWING_AREA, R.CANVAS, R.UNKNOWN, R.ICON):
                e = a.get_extents(Atspi.CoordType.SCREEN)
                if e.width < 6 or e.height < 6:                 # a drawn line
                    why = ''
        elif role in LISTS and s.contains(ST.FOCUSABLE) and not name:
            why = 'list without a name'
        if why:
            e = a.get_extents(Atspi.CoordType.SCREEN)
            out.append((app, win, path, a.get_role_name(), '%s (%d,%d %dx%d)' % (why, e.x, e.y, e.width, e.height)))
        if role in (R.TABLE_CELL,):
            return
        n = 0
        for c in kids(a, 60 if role in LISTS else 400):
            walk(c, app, win, here, out, tree, depth + 1, count)
    except GLib.Error as e:
        out.append((app, win, path, '?', 'does not answer: ' + e.message[:80]))


ENV = {k: v for k, v in os.environ.items() if k != 'NO_AT_BRIDGE'}


def apps():
    d = Atspi.get_desktop(0)
    d.clear_cache()
    return {(a.get_process_id(), a.get_name()): a for a in kids(d)}


def look(todo, tree):
    out = []
    for (pid, n), a in todo.items():
        for w in kids(a):
            try:
                if w.get_role() in (R.FRAME, R.DIALOG, R.ALERT, R.WINDOW, R.FILE_CHOOSER) and w.get_state_set().contains(ST.SHOWING):
                    if tree:
                        print('== %s: %s' % (n, line(w)))
                    walk(w, n, w.get_name() or '?', '', out, tree, 0, [0])
            except GLib.Error as e:
                out.append((n, '?', '', '?', e.message[:80]))
    return out


def every():
    import ast
    seen = set()
    src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'every.py')).read()       # its list of programs (qa/smoke/every.py lies beside it)
    ns = {'re': re, 'os': os, 'ast': ast}
    exec(src[src.index('def commands'):src.index('seen, bad')], ns)
    for name, cmd in ns['commands']():
        if cmd not in seen and not cmd.startswith('cmd /c ') and not SKIP.search(name + ' ' + cmd):
            seen.add(cmd)
            yield cmd


def main(argv):
    tree, sec, now, alle, rest = False, 4.0, False, False, []
    it = iter(argv)
    for x in it:
        if x == '--tree': tree = True
        elif x == '--sec': sec = float(next(it))
        elif x == '--now': now = True
        elif x == '--all': alle = True
        else: rest.append(x)
    Atspi.set_timeout(1500, 4000)
    Atspi.init()
    total = []
    if now:
        a = {k: v for k, v in apps().items() if not rest or k[1] in rest}
        total = look(a, tree)
        for r in total: print(' | '.join(r), flush=True)
    else:
        for cmd in (every() if alle else rest):
            before = set(apps())
            p = subprocess.Popen(cmd, shell=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True, env=ENV)
            end, new = time.time() + sec + 4, {}
            time.sleep(1.2)
            while time.time() < end:
                new = {k: v for k, v in apps().items() if k not in before}
                if any(w.get_state_set().contains(ST.SHOWING) for a in new.values() for w in kids(a)):
                    time.sleep(1.2)
                    new = {k: v for k, v in apps().items() if k not in before}
                    break
                time.sleep(.4)
            r = look(new, tree)
            print('%s: %s' % (cmd, 'no window in the tree' if not new else '%d without a name' % len(r)), flush=True)
            for x in r: print('    ' + ' | '.join(x), flush=True)
            total += r
            for sig in (15, 9):
                try: os.killpg(p.pid, sig)
                except ProcessLookupError: break
                time.sleep(.5)
            for pid, _n in new:
                try: os.kill(pid, 15)
                except (ProcessLookupError, PermissionError): pass
    print('%d controls without a name' % len(total))
    return min(99, len(total))


sys.exit(main(sys.argv[1:]))
