"""A second monitor or projector was plugged in: what shall it show? (popups/; started by the xfce4-display-settings wrapper)

Windows 2000 left this to Display Properties > Settings ("Extend my Windows desktop onto this monitor"); without a question
here the new monitor would stay dark.  The change is made with xrandr, taken back after 15 seconds without a Yes (Display
Properties' own box) and then stored where Xfce keeps it.  Exit code 0 = handled, anything else = let Xfce ask."""
import fcntl
import os
import re
import subprocess
import sys

sys.path[:0] = ['/usr/local/lib/paneless/popups', '/usr/lib/paneless/cpl2']


def outputs(text):
    """[{name, primary, geo: (w, h, x, y) or None, mode: 'WxH' or None, modes: [(w, h)]}] of everything connected"""
    out = []
    for line in text.splitlines():
        g = re.match(r'(\S+) (connected|disconnected|unknown connection) (primary )?(?:(\d+)x(\d+)\+(\d+)\+(\d+) )?', line)
        if g:
            cur = {'name': g[1], 'primary': bool(g[3]), 'modes': [],
                   'geo': tuple(map(int, g.group(4, 5, 6, 7))) if g[4] else None, 'mode': None}
            if g[2] == 'connected':
                out.append(cur)
            continue
        m = re.match(r'\s+(\d+)x(\d+)\s(.*)', line)
        if m and out and cur is out[-1]:
            cur['modes'].append((int(m[1]), int(m[2])))
            if '*' in m[3]:                               # not the size above: that one is turned with a turned screen
                cur['mode'] = '%sx%s' % (m[1], m[2])
    return out


def command(choice, old, new):
    """xrandr's arguments; None = nothing to do"""
    if choice == 'extend':
        return ['--output', old['name'], '--primary', '--output', new['name'], '--auto', '--right-of', old['name']]
    if choice == 'same':
        both = [m for m in old['modes'] if m in new['modes']]
        if not both:
            return ['--output', new['name'], '--auto', '--same-as', old['name']]
        m = '%dx%d' % max(both, key=lambda s: s[0] * s[1])
        return ['--output', old['name'], '--primary', '--mode', m, '--output', new['name'], '--mode', m, '--same-as', old['name']]
    if choice == 'only':
        return ['--output', new['name'], '--auto', '--primary', '--output', old['name'], '--off']
    return None


def undo(outs):
    args = []
    for o in outs:
        args += ['--output', o['name']]
        if o['geo']:
            args += (['--mode', o['mode']] if o['mode'] else ['--auto']) + ['--pos', '%dx%d' % o['geo'][2:]]
            args += ['--primary'] if o['primary'] else []
        else:
            args.append('--off')
    return args


def xrandr(args):
    return subprocess.run(['xrandr'] + args, capture_output=True, text=True, timeout=20)


def main():
    outs = outputs(xrandr(['--query']).stdout)
    old = next((o for o in outs if o['geo'] and o['primary']), None) or next((o for o in outs if o['geo']), None)
    if not old:
        return 1
    # Xfce's settings program has turned the new monitor on itself a moment before it asks here: with its own size on top of the old picture,
    # and the desktop then has only that size (seen with two monitors).  So: the dark one, else the one that lies on the old one.
    new = next((o for o in outs if o is not old and not o['geo']), None) or \
        next((o for o in outs if o is not old and o['geo'][2:] == old['geo'][2:]), None)
    if not new:
        return 0                                          # unplugged again, or it already shows something of its own
    if new['geo']:
        xrandr(['--output', new['name'], '--off'])
        new['geo'] = None                                 # dark is also what Cancel, "Do not use" and no answer bring back
    lock = open(os.path.join(os.environ.get('XDG_RUNTIME_DIR') or os.path.expanduser('~'), 'paneless-newmonitor.lock'), 'w')
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return 0                                          # plugged in again (loose cable): the question is on the screen already
    import popdlg
    from popdlg import Gtk
    from gi.repository import GLib
    got = []
    d = popdlg.Dialog('Display Properties', 240, 116, lambda w: (got.append(w), Gtk.main_quit()), icon='preferences-desktop-display')
    d.icon('preferences-desktop-display', 7, 7)
    d.text(35, 7, 198, 18, 'Another monitor is now connected to this computer. What do you want it to show?')
    first, radios = None, []
    for i, (key, label) in enumerate((('extend', '_Extend my Windows desktop onto this monitor'), ('same', '_Show the same picture on both monitors'),
                                      ('only', 'Show the desktop _only on this monitor'), ('none', '_Do not use this monitor'))):
        r = Gtk.RadioButton.new_with_mnemonic_from_widget(first, label)
        first = first or r
        d.put(r, 35, 32 + 13 * i, 198, 10)
        radios.append((r, key))
    d.button(129, 95, 50, 14, 'OK', 'ok', default=True)
    d.button(183, 95, 50, 14, 'Cancel', 'cancel')
    d.popup()
    first.grab_focus()
    state = {}
    for r, key in radios:
        r.connect('toggled', lambda b, k=key: b.get_active() and state.update(k=k))

    def still_there():
        if any(o['name'] == new['name'] for o in outputs(xrandr(['--current']).stdout)):
            return True
        got.append('gone')
        Gtk.main_quit()
        return False
    GLib.timeout_add_seconds(2, still_there)              # pulled out again: nothing left to ask
    Gtk.main()
    args = command(state.get('k', 'extend'), old, new) if got == ['ok'] else None
    if not args:
        return 0
    import adapter
    r = xrandr(args)
    if r.returncode or not adapter.confirm(None):
        xrandr(undo(outs))
        if r.returncode:
            popdlg.message('Display Properties', 'The new monitor could not be turned on with these settings.', 'error',
                           on_answer=lambda _w: Gtk.main_quit())
            Gtk.main()
        return 0
    adapter.keep_mode(new['name'])
    for o in outputs(xrandr(['--query']).stdout):
        if not o['geo']:
            adapter.xset('displays', '/Default/' + o['name'], 'string', o['name'])
            adapter.xset('displays', '/Default/%s/Active' % o['name'], 'bool', False)
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception as e:                                # noqa: BLE001
        print('newmonitor: %r' % e, file=sys.stderr)
        sys.exit(1)
