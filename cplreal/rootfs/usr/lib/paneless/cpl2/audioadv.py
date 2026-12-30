"""Sounds and Multimedia > Audio > Advanced: "Advanced Audio Properties" (mmsys.cpl 4897, 4898).
Speaker Setup is what the sound card can really send its sound to: PipeWire's profiles of the card (built-in speakers, headphones, a
monitor or television by HDMI, surround). The sound service remembers the choice itself. "Off" and the raw "Pro Audio" mode are left out:
the raw mode goes around the speaker limits of the Pixelbook. Acceleration and conversion belong to DirectSound: shown, greyed."""
import glob
import re

from cplbase import Sheet, act, cpl, message, surface
from w2kdlg import DlgPage, S, add_page, fit_sheet

HIDDEN = ('off', 'pro-audio')


def cards():
    """[(name, description, active, [(profile, description, reachable)])]"""
    out = []
    for c in cpl.pactl_json('cards'):
        profs = c.get('profiles') or {}
        if isinstance(profs, dict):
            profs = [dict(v, name=k) for k, v in profs.items()]
        rows = [(p['name'], p.get('description', p['name']), p.get('available', True) not in (False, 'no'), p.get('priority', 0))
                for p in profs if p['name'] not in HIDDEN and p.get('sinks', 1)]
        rows.sort(key=lambda p: -p[3])
        act_ = c.get('active_profile')
        act_ = act_.get('name') if isinstance(act_, dict) else act_
        if rows:
            out.append((c['name'], (c.get('properties') or {}).get('device.description', c['name']), act_, [r[:3] for r in rows]))
    return out


def card_of(sink):
    """The card that makes this playback device, else the first one"""
    have = cards()
    for c in have:
        tail = re.sub(r'^\w+_card\.', '', c[0])
        if sink and tail in sink:
            return c
    return have[0] if have else None


def picture(profile, desc):
    t = (profile + ' ' + desc).lower()
    for words, pic in ((('5.1', '51', '7.1', '71'), 4622), (('surround-4', '4.0', '40'), 4620), (('surround',), 4621),
                       (('hdmi', 'displayport'), 4618), (('headphone', 'headset', 'a2dp', 'hfp', 'hsp'), 4612)):
        if any(w in t for w in words):
            return pic
    return 4615 if glob.glob('/sys/class/power_supply/BAT*') else 4613


class Advanced(Sheet):
    def __init__(self, parent, card, done):
        super().__init__(S('mmsys', 5635, 'Advanced Audio Properties'), 'paneless-sounds', apply_cb=self.save, parent=parent)
        self.card, self.done = card, done
        self.now = card[2]
        p = self.sp = add_page(self, DlgPage('mmsys', '4897'))
        self.descs = {n: d for n, d, _ok in card[3]}
        items = [(n, d) for n, d, ok in card[3] if ok or n == card[2]]
        p.combo(5401, items, card[2])
        p.w[5401].connect('changed', lambda *_: (self.show_picture(), self.changed()))
        self.show_picture()
        q = add_page(self, DlgPage('mmsys', '4898'))
        for cid in (5395, 5396, 5400):
            q.sensitive(cid, False)
        for cid in (5398, 5399):
            q.text(cid, S('mmsys', 5766, 'DirectSound settings not available.'))
        fit_sheet(self)
        self.show_all()

    def choice(self):
        return self.sp.w[5401].get_active_id()

    def show_picture(self):
        n = self.choice() or ''
        s = surface('mmsys-%d' % picture(n, self.descs.get(n, '')))
        if s is not None:
            self.sp.w[5376].set_from_surface(s)

    def save(self):
        n = self.choice()
        if n and n != self.now:
            if act(['pactl', 'set-card-profile', self.card[0], n], timeout=10)[0] == 0:
                self.now = n
                self.done()
            else:
                message(self, S('mmsys', 5763, 'The sound device did not take this setup.'), title=self.get_title())
                self.sp.w[5401].set_active_id(self.now)
