"""Group Policy for the desktop of this session (hosted in paneless-tray): the policies that are a setting of the desktop and not a question that a
program asks. They are put into effect at the logon and as soon as they change; when a policy goes, what the user had before comes back.

  wallpaper, Hide all icons on Desktop, the single icons of the desktop, the four of the screen saver, Do not keep history of recently opened documents
  at the logon: gpscripts.py (programs and logon scripts)
  policywatch.py --logoff      called by paneless-shutdown: Clear history of recently opened documents on exit"""
import json
import os
import re
import shutil
import sys

import gi
import paneless_policy
from gi.repository import Gio, GLib

KEPT = os.path.join(GLib.get_user_config_dir(), 'paneless', 'before-policy.json')
AWAY = os.path.join(GLib.get_user_data_dir(), 'paneless', 'desktop-policy')
ICONS = {'{450D8FBA-AD25-11D0-98A8-0800361B1103}': 'My Documents.desktop', 'NoNetHood': 'My Network Places.desktop', 'NoInternetIcon': 'Internet Explorer.desktop'}
SAVERS = {'ssbezier.scr': 'beziers', 'scrnsave.scr': 'blank', 'ssflwbox.scr': 'flowerbox', 'ss3dfo.scr': 'flyingobjects', 'logon.scr': 'logon', 'ssmarque.scr': 'marquee',
          'ssmaze.scr': 'maze', 'ssmyst.scr': 'mystify', 'sspipes.scr': 'pipes', 'ssstars.scr': 'starfield', 'sstext3d.scr': 'text3d'}         # themefile.py's
PAPERS = '/usr/share/backgrounds/win2k'
GP = '/usr/local/lib/paneless/gpscripts.py'


class Conf:
    """xfconf"""

    def __init__(self):
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)

    def call(self, method, sig, *args):
        return self.bus.call_sync('org.xfce.Xfconf', '/org/xfce/Xfconf', 'org.xfce.Xfconf', method, GLib.Variant(sig, args), None, 0, 5000, None)

    def all(self, channel):
        try:
            return self.call('GetAllProperties', '(ss)', channel, '/').unpack()[0]
        except GLib.Error:
            return {}

    def get(self, channel, prop):
        try:
            return self.call('GetProperty', '(ss)', channel, prop).get_child_value(0).get_variant()
        except GLib.Error:
            return None

    def put(self, channel, prop, v):
        if v is None:
            self.call('ResetProperty', '(ssb)', channel, prop, False)
        else:
            self.call('SetProperty', '(ssv)', channel, prop, v)


def real(path):
    """C:\\WINNT\\Prairie Wind.bmp -> the file"""
    if path.startswith('/'):
        return path
    if '/usr/lib/paneless-explorer' not in sys.path:
        sys.path.append('/usr/lib/paneless-explorer')
    import shellns
    path = re.sub(r'(?i)%(systemroot|windir)%', lambda _m: 'C:\\WINNT', path)
    p = shellns.from_win(path) or ''
    if not os.path.isfile(p) and re.fullmatch(r'(?i)(c:\\winnt\\)?[^\\/:]+', path):          # Windows 2000 keeps its own pictures there
        name = path.rsplit('\\', 1)[-1].lower()
        p = next((os.path.join(PAPERS, n) for n in os.listdir(PAPERS) if n.lower() == name), p) if os.path.isdir(PAPERS) else p
    return p


def wanted(conf):
    """{(channel, property): value} that the policies ask for"""
    P, out = paneless_policy, {}
    b, i, s = (lambda v: GLib.Variant('b', v)), (lambda v: GLib.Variant('i', v)), (lambda v: GLib.Variant('s', v))
    if P.on('NoDesktop'):
        out['xfce4-desktop', '/desktop-icons/style'] = i(0)
    paper = P.text('Wallpaper')
    path = real(paper) if paper else ''
    if path and os.path.isfile(path):
        style = {'0': 1, '1': 2, '2': 3}.get(P.text('WallpaperStyle'), 1)
        for p in conf.all('xfce4-desktop'):
            if p.startswith('/backdrop/') and p.endswith('/last-image'):
                out['xfce4-desktop', p] = s(path)
                out['xfce4-desktop', p[:-10] + 'image-style'] = i(style)
    if P.on('NoRecentDocsHistory'):
        out['xsettings', '/Gtk/RecentFilesEnabled'] = b(False)
    c = 'xfce4-screensaver'
    active, exe = P.value('ScreenSaveActive'), SAVERS.get((P.text('SCRNSAVE.EXE') or '').replace('/', '\\').rsplit('\\', 1)[-1].lower())
    if active == 0:
        out[c, '/saver/enabled'] = out[c, '/saver/idle-activation/enabled'] = b(False)
    else:
        if exe:
            out[c, '/saver/mode'] = i(2)
            out[c, '/saver/themes/list'] = GLib.Variant('av', [s('screensavers-paneless-' + exe)])
        if exe or active:
            out[c, '/saver/enabled'] = out[c, '/saver/idle-activation/enabled'] = b(True)
        wait = P.number('ScreenSaveTimeOut', 0, 599940)
        if wait == 0:                                       # "If set to zero ... the screen saver does not start"
            out[c, '/saver/enabled'] = out[c, '/saver/idle-activation/enabled'] = b(False)
        elif wait:
            out[c, '/saver/idle-activation/delay'] = i(max(1, wait // 60))
    if P.value('ScreenSaverIsSecure') is not None:
        out[c, '/lock/saver-activation/enabled'] = b(P.on('ScreenSaverIsSecure'))
    return out


def load():
    try:
        with open(KEPT, encoding='utf-8') as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def save(d):
    if not d:
        try:
            os.unlink(KEPT)
        except FileNotFoundError:
            pass
        return
    os.makedirs(os.path.dirname(KEPT), exist_ok=True)
    with open(KEPT + '.new', 'w', encoding='utf-8') as f:
        json.dump(d, f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(KEPT + '.new', KEPT)


def apply(conf):
    want, kept = wanted(conf), load()
    new = dict(kept)
    for (ch, prop) in want:
        if ch + ' ' + prop not in kept:                     # what the user has, before the first change
            v = conf.get(ch, prop)
            new[ch + ' ' + prop] = None if v is None else [v.get_type_string(), v.print_(False)]
    if new != kept:
        save(new)
    for (ch, prop), v in want.items():
        old = conf.get(ch, prop)
        if old is None or not old.equal(v):
            conf.put(ch, prop, v)
    gone = [k for k in new if tuple(k.split(' ', 1)) not in want]
    for k in gone:
        ch, prop = k.split(' ', 1)
        try:
            conf.put(ch, prop, None if new[k] is None else GLib.Variant.parse(GLib.VariantType(new[k][0]), new[k][1], None, None))
        except (GLib.Error, TypeError, IndexError):
            pass
        del new[k]
    if gone:
        save(new)
    icons()


def icons():
    desk = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DESKTOP) or os.path.expanduser('~/Desktop')
    for name, f in ICONS.items():
        here, away = os.path.join(desk, f), os.path.join(AWAY, f)
        try:
            if paneless_policy.on(name):
                if os.path.lexists(here):
                    os.makedirs(AWAY, exist_ok=True)
                    shutil.move(here, away)
            elif os.path.lexists(away):
                if os.path.lexists(here):
                    os.unlink(away)
                else:
                    shutil.move(away, here)
        except OSError as e:
            print('policywatch: %s' % e, file=sys.stderr)


class Policies:
    def __init__(self, spawn):
        self.conf, self.wait, self.stamp = Conf(), 0, paneless_policy.stamp()
        self.monitors = []
        for d in ('/etc/paneless', paneless_policy.OWN):
            m = Gio.File.new_for_path(d).monitor_directory(Gio.FileMonitorFlags.WATCH_MOVES, None)
            m.connect('changed', self.changed)
            self.monitors.append(m)
        if self.stamp or os.path.exists(KEPT):
            self.apply()
        first = os.path.join(GLib.get_user_runtime_dir(), 'paneless-gpscripts-' + (os.environ.get('XDG_SESSION_ID') or '0'))
        if not os.path.exists(first):                       # once for each logon, not again when this program had to be started anew
            with open(first, 'w'):
                pass
            if self.stamp or os.path.exists('/etc/paneless/GroupPolicy/scripts.json'):
                spawn([GP, 'logon'])

    def changed(self, *_):
        if not self.wait and paneless_policy.stamp() != self.stamp:
            self.wait = GLib.timeout_add(300, self.apply)

    def apply(self):
        self.wait, self.stamp = 0, paneless_policy.stamp()
        try:
            apply(self.conf)
        except GLib.Error as e:
            print('policywatch: %s' % e.message, file=sys.stderr)
        return False


def start(spawn):
    return Policies(spawn)


if __name__ == '__main__' and sys.argv[1:] == ['--logoff']:
    if paneless_policy.on('ClearRecentDocsOnExit'):
        gi.require_version('Gtk', '3.0')
        from gi.repository import Gtk
        Gtk.RecentManager.get_default().purge_items()
        for _ in range(20):
            while Gtk.events_pending():
                Gtk.main_iteration()
            GLib.usleep(20000)
