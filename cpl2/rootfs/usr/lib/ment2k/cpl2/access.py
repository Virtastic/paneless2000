"""Accessibility Options (access.cpl): Keyboard, Sound, Display, Mouse, General.
Backends: xfconf 'accessibility' channel (XKB AccessX: StickyKeys, Bounce/SlowKeys = FilterKeys,
MouseKeys), xsettings (keyboard help underlines, High Contrast theme), marco visual bell (SoundSentry).
Win2K features with no Linux backend (ToggleKeys, ShowSounds, SerialKey, idle timeout, logon
desktop) are shown greyed, never as dead switches."""
import os
import sys

from cplbase import Gtk, Sheet, DRY, act, xset, xbool, xint, xfq, run, message, log, pick_tab
import w2kdlg
from w2kdlg import DlgPage, add_page, fit_sheet, S
sys.path.append('/usr/local/lib/ment2k/tray')
import trayconf  # noqa: E402

AX = 'accessibility'
# xfsettingsd's own values while these are not set
SLOW, BOUNCE = 1000, 500            # ms: Win2K's FilterKeys defaults (slow keys 1 s, repeated keys 0.5 s)
SPEEDS = [50 + round(310 * i / 8.0) for i in range(9)]          # MouseKeys' top speed, pixels a second (Win2K: up to 360)
TIMES = [5000 - 500 * i for i in range(9)]                      # ms until the top speed (Win2K: 5 s to 1 s)


def nearest(values, v):
    return min(range(len(values)), key=lambda i: abs(values[i] - v))


def gs_get(key, default):
    v = run(['gsettings', 'get', 'org.mate.Marco.general', key], 3).strip().strip("'")
    return v if v else default


class AccessibilityOptions(Sheet):
    def __init__(self, tab=None):
        super().__init__('Accessibility Options', 'preferences-desktop-accessibility', apply_cb=self.save)
        self.v0 = {
            # None = never set: off for xfsettingsd, on in Windows 2000, so the first Apply writes them
            'sticky': xbool(AX, '/StickyKeys', False), 'latch': xbool(AX, '/StickyKeys/LatchToLock', None),
            'twokeys': xbool(AX, '/StickyKeys/TwoKeysDisable', None),
            'bounce': xbool(AX, '/BounceKeys', False), 'slow': xbool(AX, '/SlowKeys', False),
            'slowdelay': xint(AX, '/SlowKeys/Delay', 0), 'bouncedelay': xint(AX, '/BounceKeys/Delay', 0),
            'mouse': xbool(AX, '/MouseKeys', False),
            'hotsticky': trayconf.get('hotkey.sticky'), 'hotfilter': trayconf.get('hotkey.filter'),
            'showsticky': trayconf.get('status.sticky'), 'showfilter': trayconf.get('status.filter'),
            'showmouse': trayconf.get('status.mouse'),     # tray/accesskeys.py
            'mousemax': xint(AX, '/MouseKeys/MaxSpeed', 0), 'mousetime': xint(AX, '/MouseKeys/TimeToMax', 0),

            'bell': gs_get('visual-bell', 'false') == 'true', 'belltype': gs_get('visual-bell-type', 'fullscreen'),
            'hc': xfq('xsettings', '/Net/ThemeName', 'MENT2K').startswith('HighContrast'),
            'hctheme': 'HighContrastInverse' if 'Inverse' in xfq('xsettings', '/Net/ThemeName', '') else 'HighContrastInverse',
        }
        self.v = dict(self.v0)
        for k, d in (('latch', True), ('twokeys', True), ('slowdelay', SLOW), ('bouncedelay', BOUNCE), ('mousemax', SPEEDS[4]),
                     ('mousetime', TIMES[4])):
            if self.v0[k] is None or (not isinstance(d, bool) and self.v0[k] <= 0):
                self.v[k] = d
        self.build()
        fit_sheet(self)
        self.show_all()
        pick_tab(self, tab)

    def build(self):
        kb = self.kb = DlgPage('access', '201'); add_page(self, kb)
        kb.check(1031, self.v['sticky']); kb.check(1055, self.v['bounce'] or self.v['slow'])
        kb.check(1042, False)
        for cid in (1042, 1033, 1000):                      # GTK has no such setting (since 3.10)
            kb.sensitive(cid, False)
        kb.click(1032, self.sticky_settings)
        kb.click(1050, self.filter_settings)
        snd = self.snd = DlgPage('access', '202'); add_page(self, snd)
        snd.check(1077, self.v['bell'])
        snd.click(1078, self.sentry_settings)
        snd.check(1079, False); snd.sensitive(1079, False)
        dsp = self.dsp = DlgPage('access', '204'); add_page(self, dsp)
        dsp.check(1034, self.v['hc'])
        dsp.click(1035, self.hc_settings)
        for cid in (1034, 1035):                            # our windows are unreadable in GTK's high contrast themes
            dsp.sensitive(cid, bool(self.v['hc']))          # only to switch it off where it is on
        ms = self.ms = DlgPage('access', '205'); add_page(self, ms)
        ms.check(1081, self.v['mouse'])
        ms.click(1003, self.mouse_settings)
        gen = self.gen = DlgPage('access', '203'); add_page(self, gen)
        gen.combo(1038, ['5', '10', '15', '20', '25', '30'], '5')
        gen.check(1039, True); gen.check(1040, True)
        for cid in (1037, 1038, 1010, 1041, 1118, 1119, 1039, 1040):
            gen.sensitive(cid, False)
        for page in (kb, snd, dsp, ms):
            page.watch(self.changed)

    # ------------------------------------------------------------------ settings dialogs
    def sticky_settings(self):
        d = w2kdlg.dialog(self, 'access', '206')
        p = d.page
        p.check(1043, self.v['hotsticky'])
        p.check(1044, self.v['latch']); p.check(1045, self.v['twokeys'])
        p.check(1007, True); p.sensitive(1007, False)
        p.check(1011, self.v['showsticky'])
        d.show_all()
        if d.run() == Gtk.ResponseType.OK:
            self.v['latch'], self.v['twokeys'], self.v['hotsticky'] = p.check(1044), p.check(1045), p.check(1043)
            self.v['showsticky'] = p.check(1011)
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
        p.check(1071, True); p.sensitive(1071, False)
        p.check(1072 if self.v['hctheme'] == 'HighContrastInverse' else 1073, True)
        p.combo(1075, ['High Contrast Black', 'High Contrast White'], 'High Contrast Black')
        p.sensitive(1074, False); p.sensitive(1075, False)
        d.show_all()
        if d.run() == Gtk.ResponseType.OK:
            self.v['hctheme'] = 'HighContrastInverse' if p.check(1072) else 'HighContrast'
            self.changed()
        d.destroy()

    def mouse_settings(self):
        d = w2kdlg.dialog(self, 'access', '210')
        p = d.page
        p.check(1001, False); p.check(1018, True); p.check(1004, self.v['showmouse'])
        for cid in (1001, 1002, 1018, 1019):
            p.sensitive(cid, False)
        for cid, key, values in ((603, 'mousemax', SPEEDS), (604, 'mousetime', TIMES)):
            p.w[cid].set_range(0, 8)
            p.w[cid].set_value(nearest(values, self.v[key]))
        d.show_all()
        if d.run() == Gtk.ResponseType.OK:
            self.v['mousemax'] = SPEEDS[int(p.w[603].get_value())]
            self.v['mousetime'] = TIMES[int(p.w[604].get_value())]
            self.v['showmouse'] = p.check(1004)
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
        o = self.v0
        for key, prop in (('latch', '/StickyKeys/LatchToLock'), ('twokeys', '/StickyKeys/TwoKeysDisable'), ('sticky', '/StickyKeys'),
                          ('slowdelay', '/SlowKeys/Delay'), ('bouncedelay', '/BounceKeys/Delay'),
                          ('bounce', '/BounceKeys'), ('slow', '/SlowKeys'),
                          ('mousemax', '/MouseKeys/MaxSpeed'), ('mousetime', '/MouseKeys/TimeToMax'), ('mouse', '/MouseKeys')):
            if v[key] != o[key]:
                xset(AX, prop, 'bool' if isinstance(v[key], bool) else 'int', v[key])
        for key, name in (('hotsticky', 'hotkey.sticky'), ('hotfilter', 'hotkey.filter'), ('showsticky', 'status.sticky'),
                          ('showfilter', 'status.filter'), ('showmouse', 'status.mouse')):
            if v[key] != o[key]:
                if DRY:
                    log('would set tray.conf', name, '=', v[key])
                else:
                    trayconf.put(name, v[key])

        if (v['bell'], v['belltype']) != (o['bell'], o['belltype']):
            act(['gsettings', 'set', 'org.mate.Marco.general', 'visual-bell', 'true' if v['bell'] else 'false'])
            act(['gsettings', 'set', 'org.mate.Marco.general', 'visual-bell-type', v['belltype']])
        if (v['hc'], v['hctheme']) != (o['hc'], o['hctheme']):
            if v['hc']:
                if not o['hc']:
                    prev = xfq('xsettings', '/Net/ThemeName', 'MENT2K')
                    path = os.path.expanduser('~/.config/ment2k/theme-before-high-contrast')
                    if DRY:
                        log('would write', path, prev)
                    else:
                        os.makedirs(os.path.dirname(path), exist_ok=True)
                        with open(path, 'w') as f:
                            f.write(prev + '\n')
                xset('xsettings', '/Net/ThemeName', 'string', v['hctheme'])
            else:
                try:
                    prev = open(os.path.expanduser('~/.config/ment2k/theme-before-high-contrast')).read().strip() or 'MENT2K'
                except OSError:
                    prev = 'MENT2K'
                xset('xsettings', '/Net/ThemeName', 'string', prev)
        self.v0 = dict(v)
