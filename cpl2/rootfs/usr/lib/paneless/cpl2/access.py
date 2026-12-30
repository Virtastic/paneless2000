"""Accessibility Options (access.cpl): Keyboard, Sound, Display, Mouse, General.
Backends: xfconf 'accessibility' channel (XKB AccessX: StickyKeys, Bounce/SlowKeys = FilterKeys,
MouseKeys), tray/accesskeys.py (the shortcuts, ToggleKeys, the tones, the idle timeout), schemes/apply (High Contrast), marco
visual bell (SoundSentry), cues.py (extra keyboard help, ShowSounds). paneless-access-helper (General: the logon desktop and new users).
SerialKey has nothing behind it here and is shown greyed, never as a dead switch."""
import grp
import json
import os
import sys

from cplbase import GLib, Gtk, Sheet, DRY, act, run_live, xset, xbool, xint, xfq, run, message, log, pick_tab
import cues
import w2kdlg
from w2kdlg import DlgPage, add_page, fit_sheet, S
sys.path += ['/usr/local/lib/paneless/tray', '/usr/local/lib/paneless/access']
import trayconf  # noqa: E402
import accessdefaults  # noqa: E402

AX = 'accessibility'
SCHEMER = os.environ.get('PANELESS_SCHEMER', '/usr/local/lib/paneless/schemes/apply')
HC_FILE = os.path.expanduser('~/.config/paneless/high-contrast')     # the scheme High Contrast uses
HC_BLACK, HC_WHITE = 'High Contrast Black (large)', 'High Contrast White (large)'      # access.cpl's strings 28 and 27
# tray.conf: (key of self.v, name there, default)
TRAY = [('hotsticky', 'hotkey.sticky', True), ('hotfilter', 'hotkey.filter', True), ('hotmouse', 'hotkey.mouse', True),
        ('hottoggle', 'hotkey.toggle', True), ('hothc', 'hotkey.contrast', True), ('toggle', 'togglekeys', False),
        ('showsticky', 'status.sticky', True), ('showfilter', 'status.filter', True), ('showmouse', 'status.mouse', True),
        ('soundsticky', 'sound.sticky', True), ('warn', 'access.warn', True), ('sound', 'access.sound', True),
        ('timeout', 'timeout', False)]
# xfsettingsd's own values while these are not set
SLOW, BOUNCE = 1000, 500            # ms: Win2K's FilterKeys defaults (slow keys 1 s, repeated keys 0.5 s)
SPEEDS = [50 + round(310 * i / 8.0) for i in range(9)]          # MouseKeys' top speed, pixels a second (Win2K: up to 360)
TIMES = [5000 - 500 * i for i in range(9)]                      # ms until the top speed (Win2K: 5 s to 1 s)


def nearest(values, v):
    return min(range(len(values)), key=lambda i: abs(values[i] - v))


def administrator():
    try:
        return os.geteuid() == 0 or grp.getgrnam('sudo').gr_gid in os.getgroups()
    except KeyError:
        return False


HELPER = '/usr/local/libexec/paneless-access-helper'


def push(v, *where):
    """The settings for the logon desktop ('logon') or for new users ('newusers'); polkit asks for the password.
    '' = done, None = the question was cancelled, or what went wrong."""
    d = {k: v[k] for k in v if k in accessdefaults.YESNO or k in accessdefaults.NUMBER or k in ('belltype', 'hcname')}
    for k, (low, high) in accessdefaults.NUMBER.items():
        if d.get(k):
            d[k] = max(low, min(high, d[k]))
        else:                                                               # never set: the default stays the default
            d.pop(k, None)
    if d.get('belltype') not in accessdefaults.BELLS:
        d.pop('belltype', None)
    rc, out = act([HELPER, *where], root=True, input=json.dumps({k: x for k, x in d.items() if x is not None}))
    return '' if rc == 0 else None if rc == 126 else out.strip() or 'Error %d' % rc


def gs_get(key, default):
    v = run(['gsettings', 'get', 'org.mate.Marco.general', key], 3).strip().strip("'")
    return v if v else default


class AccessibilityOptions(Sheet):
    def __init__(self, tab=None):
        super().__init__('Accessibility Options', 'preferences-desktop-accessibility', apply_cb=self.save)
        self.v0 = self.settings()
        self.v = dict(self.v0)
        for k, d in (('latch', True), ('twokeys', True), ('slowdelay', SLOW), ('bouncedelay', BOUNCE), ('mousemax', SPEEDS[4]),
                     ('mousetime', TIMES[4])):
            if self.v0[k] is None or (not isinstance(d, bool) and self.v0[k] <= 0):
                self.v[k] = d
        self.build()
        fit_sheet(self)
        self.show_all()
        pick_tab(self, tab)

    @staticmethod
    def settings():
        v = {
            # None = never set: off for xfsettingsd, on in Windows 2000, so the first Apply writes them
            'sticky': xbool(AX, '/StickyKeys', False), 'latch': xbool(AX, '/StickyKeys/LatchToLock', None),
            'twokeys': xbool(AX, '/StickyKeys/TwoKeysDisable', None),
            'bounce': xbool(AX, '/BounceKeys', False), 'slow': xbool(AX, '/SlowKeys', False),
            'slowdelay': xint(AX, '/SlowKeys/Delay', 0), 'bouncedelay': xint(AX, '/BounceKeys/Delay', 0),
            'mouse': xbool(AX, '/MouseKeys', False),
            'mousemax': xint(AX, '/MouseKeys/MaxSpeed', 0), 'mousetime': xint(AX, '/MouseKeys/TimeToMax', 0),

            'bell': gs_get('visual-bell', 'false') == 'true', 'belltype': gs_get('visual-bell-type', 'fullscreen'),
            'hc': os.path.exists(os.path.expanduser('~/.config/paneless/before-high-contrast.json')),
            'hcname': AccessibilityOptions.hc_name(), 'minutes': trayconf.number('timeout.minutes', 5),
        }
        v.update(keyhelp=cues.load()['keyboard'], showsounds=cues.load()['sounds'])
        v.update({k: trayconf.get(name, d) for k, name, d in TRAY})
        return v

    @staticmethod
    def hc_name():
        try:
            with open(HC_FILE, encoding='utf-8') as f:
                return f.read().strip() or HC_BLACK
        except OSError:
            return HC_BLACK

    def build(self):
        kb = self.kb = DlgPage('access', '201'); add_page(self, kb)
        kb.check(1031, self.v['sticky']); kb.check(1055, self.v['bounce'] or self.v['slow'])
        kb.check(1042, self.v['toggle'])
        kb.check(1000, self.v['keyhelp'])
        kb.click(1033, self.toggle_settings)
        kb.click(1032, self.sticky_settings)
        kb.click(1050, self.filter_settings)
        snd = self.snd = DlgPage('access', '202'); add_page(self, snd)
        snd.check(1077, self.v['bell'])
        snd.click(1078, self.sentry_settings)
        snd.check(1079, self.v['showsounds'])
        dsp = self.dsp = DlgPage('access', '204'); add_page(self, dsp)
        dsp.check(1034, self.v['hc'])
        dsp.click(1035, self.hc_settings)
        ms = self.ms = DlgPage('access', '205'); add_page(self, ms)
        ms.check(1081, self.v['mouse'])
        ms.click(1003, self.mouse_settings)
        gen = self.gen = DlgPage('access', '203'); add_page(self, gen)
        gen.combo(1038, ['5', '10', '15', '20', '25', '30'], str(self.v['minutes']))
        gen.check(1037, self.v['timeout']); gen.check(1039, self.v['warn']); gen.check(1040, self.v['sound'])
        gen.w[1037].connect('toggled', lambda w: gen.sensitive(1038, w.get_active()))
        gen.sensitive(1038, self.v['timeout'])
        for cid in (1010, 1041):
            gen.sensitive(cid, False)
        for cid in (1118, 1119):                            # for administrators, as in Windows
            gen.sensitive(cid, administrator())
        for page in (kb, snd, dsp, ms, gen):
            page.watch(self.changed)

    # ------------------------------------------------------------------ settings dialogs
    def sticky_settings(self):
        d = w2kdlg.dialog(self, 'access', '206')
        p = d.page
        p.check(1043, self.v['hotsticky'])
        p.check(1044, self.v['latch']); p.check(1045, self.v['twokeys'])
        p.check(1007, self.v['soundsticky'])
        p.check(1011, self.v['showsticky'])
        d.show_all()
        if d.run() == Gtk.ResponseType.OK:
            self.v['latch'], self.v['twokeys'], self.v['hotsticky'] = p.check(1044), p.check(1045), p.check(1043)
            self.v['showsticky'], self.v['soundsticky'] = p.check(1011), p.check(1007)
            self.changed()
        d.destroy()

    def toggle_settings(self):
        d = w2kdlg.dialog(self, 'access', '208')
        d.page.check(1076, self.v['hottoggle'])
        d.show_all()
        if d.run() == Gtk.ResponseType.OK:
            self.v['hottoggle'] = d.page.check(1076)
            self.changed()
        d.destroy()

    def filter_settings(self):
        d = w2kdlg.dialog(self, 'access', '207')
        p = d.page
        p.check(1046, self.v['hotfilter'])
        p.check(1048 if self.v['slow'] else 1047, True)
        delays = {'bouncedelay': self.v['bouncedelay'], 'slowdelay': self.v['slowdelay']}
        p.click(1059, lambda: self.delay_settings(d, delays, 'bouncedelay', '217', 1057, 1056, [500, 700, 1000, 1500, 2000]))
        p.click(1066, lambda: self.delay_settings(d, delays, 'slowdelay', '209', 1064, 1068, [100, 300, 500, 700, 1000, 1400, 2000]))
        p.sensitive(1069, False)
        p.check(1070, self.v['showfilter'])

        def which(*_):
            p.sensitive(1059, p.check(1047)); p.sensitive(1066, p.check(1048))
        p.w[1048].connect('toggled', which); which()
        d.show_all()
        if d.run() == Gtk.ResponseType.OK:
            self.v['slow'], self.v['hotfilter'] = p.check(1048), p.check(1046)
            self.v['showfilter'] = p.check(1070)
            self.v.update(delays)
            self.changed()
        d.destroy()

    def delay_settings(self, parent, delays, key, dlg, bar, edit, values):
        """Advanced Settings for FilterKeys: one trackbar (ms) with its read-only seconds."""
        d = w2kdlg.dialog(parent, 'access', dlg)
        p = d.page
        for cid in (1060, 1061, 1062, 1063, 1065, 1067, 1109, 1110, 1111, 1112, 1086):      # RepeatKeys: the Keyboard applet's
            p.sensitive(cid, False)
        if 1060 in p.w:
            p.check(1061, True)

        def show(*_):
            p.text(edit, '%.1f' % (values[int(p.w[bar].get_value())] / 1000.0))
        p.w[bar].set_range(0, len(values) - 1)
        p.w[bar].set_value(nearest(values, delays[key]))
        p.w[bar].connect('value-changed', show); show()
        d.show_all()
        if d.run() == Gtk.ResponseType.OK:
            delays[key] = values[int(p.w[bar].get_value())]
        d.destroy()

    def sentry_settings(self):
        d = w2kdlg.dialog(self, 'access', '211')
        p = d.page
        p.combo(1080, [('none', S('access', 6, '[None]')), ('frame_flash', S('access', 7, 'Flash active caption bar')),
                       ('frame_flash2', S('access', 8, 'Flash active window')), ('fullscreen', S('access', 9, 'Flash desktop'))],
                self.v['belltype'] if self.v['bell'] else 'none')
        p.combo(1016, [('none', S('access', 14, '[None]')), ('fullscreen', S('access', 15, 'Flash screen'))], 'fullscreen')
        p.sensitive(1016, False)
        d.show_all()
        if d.run() == Gtk.ResponseType.OK:
            t = p.w[1080].get_active_id()
            if t == 'none':
                self.snd.check(1077, False)
            else:
                self.v['belltype'] = 'frame_flash' if t.startswith('frame') else 'fullscreen'
            self.changed()
        d.destroy()

    def hc_settings(self):
        d = w2kdlg.dialog(self, 'access', '212')
        p = d.page
        p.check(1071, self.v['hothc'])
        name = self.v['hcname']
        p.check({HC_BLACK: 1072, HC_WHITE: 1073}.get(name, 1074), True)
        p.combo(1075, run([SCHEMER, '--list'], 10).splitlines() or [HC_BLACK, HC_WHITE], name)
        p.sensitive(1075, p.check(1074))
        p.w[1074].connect('toggled', lambda w: p.sensitive(1075, w.get_active()))
        d.show_all()
        if d.run() == Gtk.ResponseType.OK:
            self.v['hothc'] = p.check(1071)
            self.v['hcname'] = HC_BLACK if p.check(1072) else HC_WHITE if p.check(1073) else p.w[1075].get_active_id() or HC_BLACK
            self.changed()
        d.destroy()

    def mouse_settings(self):
        d = w2kdlg.dialog(self, 'access', '210')
        p = d.page
        p.check(1001, self.v['hotmouse']); p.check(1018, True); p.check(1004, self.v['showmouse'])
        for cid in (1002, 1018, 1019):                      # the X server's MouseKeys have neither
            p.sensitive(cid, False)
        for cid, key, values in ((603, 'mousemax', SPEEDS), (604, 'mousetime', TIMES)):
            p.w[cid].set_range(0, 8)
            p.w[cid].set_value(nearest(values, self.v[key]))
        d.show_all()
        if d.run() == Gtk.ResponseType.OK:
            self.v['mousemax'] = SPEEDS[int(p.w[603].get_value())]
            self.v['mousetime'] = TIMES[int(p.w[604].get_value())]
            self.v['showmouse'], self.v['hotmouse'] = p.check(1004), p.check(1001)
            self.changed()
        d.destroy()

    # ------------------------------------------------------------------ apply
    def save(self):
        v = self.v
        v['sticky'] = self.kb.check(1031)
        filt = self.kb.check(1055)
        v['bounce'], v['slow'] = (filt and not v['slow'], filt and v['slow']) if filt else (False, False)

        v['bell'] = self.snd.check(1077)
        v['hc'] = self.dsp.check(1034)
        v['mouse'] = self.ms.check(1081)
        v['toggle'] = self.kb.check(1042)
        v['keyhelp'], v['showsounds'] = self.kb.check(1000), self.snd.check(1079)
        v['timeout'], v['warn'], v['sound'] = self.gen.check(1037), self.gen.check(1039), self.gen.check(1040)
        v['minutes'] = int(self.gen.w[1038].get_active_id() or 5)
        o = self.v0
        for key, prop in (('latch', '/StickyKeys/LatchToLock'), ('twokeys', '/StickyKeys/TwoKeysDisable'), ('sticky', '/StickyKeys'),
                          ('slowdelay', '/SlowKeys/Delay'), ('bouncedelay', '/BounceKeys/Delay'),
                          ('bounce', '/BounceKeys'), ('slow', '/SlowKeys'),
                          ('mousemax', '/MouseKeys/MaxSpeed'), ('mousetime', '/MouseKeys/TimeToMax'), ('mouse', '/MouseKeys')):
            if v[key] != o[key]:
                xset(AX, prop, 'bool' if isinstance(v[key], bool) else 'int', v[key])
        for key, name in [(k, n) for k, n, _d in TRAY] + [('minutes', 'timeout.minutes')]:
            if v[key] != o[key]:
                if DRY:
                    log('would set tray.conf', name, '=', v[key])
                else:
                    trayconf.put(name, v[key])

        cues.put(keyboard=v['keyhelp'], sounds=v['showsounds'])
        if (v['bell'], v['belltype']) != (o['bell'], o['belltype']):
            act(['gsettings', 'set', 'org.mate.Marco.general', 'visual-bell', 'true' if v['bell'] else 'false'])
            act(['gsettings', 'set', 'org.mate.Marco.general', 'visual-bell-type', v['belltype']])
        if v['hcname'] != o['hcname'] and not DRY:
            os.makedirs(os.path.dirname(HC_FILE), exist_ok=True)
            with open(HC_FILE, 'w', encoding='utf-8') as f:
                f.write(v['hcname'] + '\n')
        if v['hc'] != o['hc'] or v['hc'] and v['hcname'] != o['hcname']:
            run_live([SCHEMER, '--high-contrast', 'on' if v['hc'] else 'off'])
            cues.wine()
        where = [w for cid, w in ((1118, 'logon'), (1119, 'newusers')) if self.gen.check(cid)]
        if where:
            wrong = push(v, *where)
            if wrong:
                message(self, wrong, Gtk.MessageType.ERROR)
            if wrong == '':                                                 # done once, not a state
                self.gen.check(1118, False); self.gen.check(1119, False)
            GLib.idle_add(lambda: self.apply.set_sensitive(wrong != '') and False)
        self.v0 = dict(v)
