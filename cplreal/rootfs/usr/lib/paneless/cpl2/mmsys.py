"""Sounds and Multimedia Properties: the Sounds page on mmsys.cpl's own layout (4876, 4877) with a sound per event;
Audio and Hardware come from apps/. A scheme is a freedesktop sound theme in ~/.local/share/sounds: every program that
plays event sounds (libcanberra) follows it at once, and the log on and log off sounds do too (sounds/)."""
import filecmp
import glob
import os
import re
import shutil
import struct

from cplbase import Gtk, Gdk, GLib, cpl, read, run, spawn, message, paint, pick_tab, DRY, log
import paneless_a11y as a11y  # noqa: E402
import audioadv
import hwinfo
import sounddev
import w2kdlg
from mouse import hardware_page
from w2kdlg import DlgPage, add_page, fit_sheet, S

HOME_THEMES = os.path.expanduser('~/.local/share/sounds')
MEDIA = '/usr/share/paneless/media'
STOCK = 'Windows2000'
CURRENT = 'paneless-current'              # changed events that were not saved as a scheme
NONE = S('mmsys', 5676, '(None)')
EVENTS = [sid for _n, sid in cpl.SOUND_EVENTS if sid]
ALSO = {'bell': ('bell-terminal', 'bell-window-system')}        # other names of the same event


def is_wave(path):
    """A PCM .wav file, the kind libcanberra plays."""
    try:
        with open(path, 'rb') as f:
            head = f.read(12)
            if head[:4] != b'RIFF' or head[8:] != b'WAVE':
                return False
            while True:
                tag, size = struct.unpack('<4sI', f.read(8))
                if tag == b'fmt ':
                    kind, ch, _r, _b, _a, bits = struct.unpack('<HHIIHH', f.read(16))
                    return kind in (1, 0xFFFE) and ch in (1, 2) and bits in (8, 16, 24, 32)
                f.seek(size + (size & 1), 1)
    except (OSError, struct.error):
        return False


def preferred_only(on=None):
    """'Use only preferred devices': a setting of the sound service (scripts/paneless/preferred-only.lua), kept by it for this user"""
    if on is not None:
        return run(['wpctl', 'settings', '--save', 'paneless.preferred-only', 'true' if on else 'false'], 5)
    m = re.search(r'^\s*Value: (true|false)', run(['wpctl', 'settings', 'paneless.preferred-only'], 5), re.M)
    return m and m[1] == 'true'


class MuteButton(Gtk.DrawingArea):
    """mmsys.cpl's own flat speaker button: a picture each for normal, under the pointer and pressed, on and muted."""

    def __init__(self, clicked):
        super().__init__()
        a11y.live(self, lambda: ('toggle button', 'Mute', 'pf' + ('P' if self.muted else '') + ('F' if self.has_focus() else '')), lambda: self.clicked())
        self.clicked, self.muted, self.state = clicked, False, 0
        self.set_can_focus(True)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.ENTER_NOTIFY_MASK |
                        Gdk.EventMask.LEAVE_NOTIFY_MASK | Gdk.EventMask.KEY_PRESS_MASK)
        self.connect('draw', self.draw)
        for sig, st in (('enter-notify-event', 1), ('leave-notify-event', 0), ('button-press-event', 2)):
            self.connect(sig, lambda w, ev, st=st: self.set(st))
        self.connect('button-release-event', lambda *_: self.state == 2 and (self.set(1), self.clicked()) and True)
        self.connect('key-press-event', lambda w, ev: ev.keyval in (Gdk.KEY_space, Gdk.KEY_Return) and (self.clicked() or True))

    def set(self, state):
        self.state = state
        self.queue_draw()

    def draw(self, w, cr):
        paint(cr, 'mmsys-%d' % (4382 + self.state + (3 if self.muted else 0)), 0, 0)
        if not self.get_sensitive():
            cr.set_source_rgba(212 / 255.0, 208 / 255.0, 200 / 255.0, 0.6)
            cr.paint()
        return True


def slug(name):
    return 'paneless-' + (re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-') or 'scheme')


def write_theme(tid, name, sounds):
    """sounds: {event id: file or ''}. Links, as Windows stores the path: the file stays where it is."""
    root = os.path.join(HOME_THEMES, tid)
    if DRY:
        log('would write sound theme', root, sounds)
        return
    new = root + '.new'
    shutil.rmtree(new, ignore_errors=True)
    os.makedirs(os.path.join(new, 'stereo'))
    with open(os.path.join(new, 'index.theme'), 'w', encoding='utf-8') as f:
        f.write('[Sound Theme]\nName=%s\nInherits=%s\nDirectories=stereo\n\n[stereo]\nOutputProfile=stereo\n' % (name, STOCK))
    for sid, path in sounds.items():
        for s in (sid,) + ALSO.get(sid, ()):
            base = os.path.join(new, 'stereo', s)
            if path:
                os.symlink(path, base + '.wav')
            else:
                open(base + '.disabled', 'w').close()
    shutil.rmtree(root, ignore_errors=True)
    os.rename(new, root)
    os.utime(HOME_THEMES)                           # libcanberra's cache looks at this folder's time


KIND = 'Sound, video and game controllers'


class SoundsProperties2(cpl.SoundsProperties):
    def build_sounds(self):
        self.media = sorted(filter(is_wave, glob.glob(MEDIA + '/*.wav')), key=lambda p: os.path.basename(p).lower())
        self.mute = MuteButton(self.toggle_mute)
        p = self.sp = add_page(self, DlgPage('mmsys', '4876', custom={8977: lambda c: self.mute}), 'Sounds')
        tv = self.ev_view = p.w[6682]
        for c in tv.get_columns():
            tv.remove_column(c)
        self.ev_store = Gtk.TreeStore(str, str, str)
        tv.set_model(self.ev_store)
        tv.set_headers_visible(False)
        col = Gtk.TreeViewColumn('')
        pr, tr = Gtk.CellRendererPixbuf(), Gtk.CellRendererText()
        col.pack_start(pr, False); col.add_attribute(pr, 'icon-name', 0)
        col.pack_start(tr, True); col.add_attribute(tr, 'text', 1)
        tv.append_column(col)
        self.name, self.scheme, self.play, self.volume = p.w[6681], p.w[8966], p.w[8962], p.w[6671]
        self.play.set_label('')
        self.play.connect_after('draw', self.draw_play)
        self.play.set_tooltip_text('Play')
        p.on(8962, 'clicked', lambda *_: self.play_selected())
        p.click(8971, self.browse)
        p.click(8965, self.save_as)
        p.click(8964, self.delete)
        self.loading = True
        cur = cpl.xsetting('/Net/SoundThemeName', STOCK)
        if cpl.xsetting('/Net/EnableEventSounds', 'true') != 'true' or cur not in self.themes:
            cur = ''
        self.fill_schemes(cur)
        self.load(cur)
        self.saved = dict(self.sounds)
        self.loading = False
        tv.get_selection().connect('changed', lambda *_: self.on_event())
        self.name.connect('changed', self.on_name)
        self.name.get_child().connect('activate', self.typed)
        self.name.get_child().connect('focus-out-event', lambda *_: self.typed() and False)
        self.scheme.connect('changed', self.on_scheme)
        self.fill_events()
        # volume and mute act at once, as in Windows
        self.volume.set_range(0, 100)
        self.volume.set_increments(5, 10)
        self.volume.tick_freq = 10
        self.volume.set_value(self.get_volume())
        self.volume.connect('value-changed', lambda s: run(['pactl', 'set-sink-volume', '@DEFAULT_SINK@', '%d%%' % s.get_value()], 3))
        self.vol_icon = p.w[6666]
        self.vol_icon.set_active(cpl.trayconf().get('volume'))
        self.vol_icon.connect('toggled', self.changed)
        self.show_mute()
        have = bool(run(['pactl', 'get-default-sink'], 3).strip())
        for cid in (6671, 6674, 6675, 8977):
            p.sensitive(cid, have)

    @staticmethod
    def draw_play(b, cr):
        cr.push_group()
        paint(cr, 'mmsys-4608', 0, 0)
        cr.pop_group_to_source()
        cr.paint_with_alpha(1 if b.get_sensitive() else 0.4)
        return False

    def show_mute(self):
        self.mute.muted = 'yes' in run(['pactl', 'get-sink-mute', '@DEFAULT_SINK@'], 3)
        self.mute.set_tooltip_text('Turn mute off' if self.mute.muted else 'Mute')
        self.mute.queue_draw()

    def toggle_mute(self):
        run(['pactl', 'set-sink-mute', '@DEFAULT_SINK@', 'toggle'], 3)
        self.show_mute()

    # schemes ---------------------------------------------------------------
    def fill_schemes(self, active):
        self.scheme.remove_all()
        self.scheme.append('', 'No Sounds')
        for tid, name in sorted(self.themes.items(), key=lambda kv: kv[1].lower()):
            if tid != CURRENT:
                self.scheme.append(tid, 'Windows Default' if tid == STOCK else name)
        self.scheme.set_active_id(active)
        if active == CURRENT:                       # changed, not saved: no scheme name, as in Windows
            self.scheme.set_active(-1)
            self.scheme.get_child().set_text('')

    def load(self, tid):
        """The sound of every event in a scheme: {event id: file, '' = none}."""
        self.sounds = {}
        for sid in EVENTS:
            f = cpl.sound_file(tid, sid) if tid else ''
            f = os.path.realpath(f) if f else ''
            if f.startswith('/usr/share/sounds/'):  # show Windows' own file name
                f = next((m for m in self.media if filecmp.cmp(m, f, shallow=False)), f)
            self.sounds[sid] = f if f and os.path.isfile(f) else ''

    def on_scheme(self, *_):
        if self.loading or self.scheme.get_active_id() is None:
            return
        self.load(self.scheme.get_active_id())
        self.fill_events()
        self.changed()

    def scheme_is(self, tid):
        """Are the sounds on the page exactly those of this scheme?"""
        now = self.sounds
        self.load(tid)
        same, self.sounds = self.sounds == now, now
        return same

    def save_as(self):
        d = w2kdlg.dialog(self, 'mmsys', '4877')
        e = d.page.w[8960]
        cur = self.scheme.get_active_id()
        e.set_text(self.themes.get(cur, '') if cur and cur != STOCK else '')
        e.connect('activate', lambda *_: d.response(Gtk.ResponseType.OK))
        d.show_all()
        while d.run() == Gtk.ResponseType.OK:
            name = ' '.join(e.get_text().split())
            tid = slug(name)
            if not name or not name.isprintable() or len(name) > 60 or tid == CURRENT or name.lower() in ('windows default', 'no sounds', 'windows 2000'):
                message(d, S('mmsys', 6158, 'You cannot use the name %s for a scheme.') % name, title=S('mmsys', 6156, 'Save Scheme'))
                continue
            if tid in self.themes and not self.ask(d, S('mmsys', 6160, 'A scheme named %s already exists. Replace it?') % name,
                                                   S('mmsys', 6156, 'Save Scheme')):
                continue
            write_theme(tid, name, self.sounds)
            self.themes = cpl.sound_themes()
            self.loading = True
            self.fill_schemes(tid)
            self.loading = False
            self.changed()
            break
        d.destroy()
        self.on_event()

    def delete(self):
        tid = self.scheme.get_active_id()
        root = os.path.join(HOME_THEMES, tid or '-')
        if not tid or not tid.startswith('paneless-') or not os.path.isdir(root) or \
                not self.ask(self, S('mmsys', 6157, 'Are you sure you want to remove the %s sound scheme?') % self.themes.get(tid, tid),
                             S('mmsys', 6147, 'Change Scheme')):
            return
        if DRY:
            log('would remove', root)
        else:
            if cpl.xsetting('/Net/SoundThemeName') == tid:      # the sounds stay as they are, only the name goes
                write_theme(CURRENT, 'Current', self.sounds)
                cpl.xfq_set('xsettings', '/Net/SoundThemeName', 'string', CURRENT)
            shutil.rmtree(root)
            os.utime(HOME_THEMES)
        self.themes = cpl.sound_themes()
        self.loading = True
        self.fill_schemes(CURRENT)
        self.loading = False
        self.changed()
        self.on_event()

    @staticmethod
    def ask(parent, text, title):
        q = Gtk.MessageDialog(transient_for=parent, modal=True, message_type=Gtk.MessageType.QUESTION,
                              buttons=Gtk.ButtonsType.YES_NO, text=text)
        q.set_title(title)
        q.set_default_response(Gtk.ResponseType.NO)
        r = q.run()
        q.destroy()
        return r == Gtk.ResponseType.YES

    # audio -----------------------------------------------------------------
    def build_audio(self):
        p = self.au = add_page(self, DlgPage('mmsys', '4866'), 'Audio')
        self.dev_combos = {'sinks': p.w[6662], 'sources': p.w[6663]}
        for kind, vol, adv in (('sinks', 6667, 6670), ('sources', 6668, 6672)):
            p.click(vol, lambda k=kind: cpl.sndvol(k))
            self.fill_devices(kind)
            self.dev_combos[kind].connect('changed', self.changed)
        p.click(6670, self.advanced)
        p.sensitive(6670, bool(audioadv.cards()))
        for cid in (6672, 6664, 6669, 6673):                # nothing plays MIDI here
            p.sensitive(cid, False)
        self.only = preferred_only()                        # None: the sound service is not there or does not know it yet
        p.check(6665, bool(self.only))
        p.sensitive(6665, self.only is not None)
        p.w[6665].connect('toggled', self.changed)

    def fill_devices(self, kind):
        """The devices of one kind; the preferred one is the sound service's default."""
        rows = [(d['name'], d.get('description', d['name'])) for d in cpl.pactl_json(kind) if not d['name'].endswith('.monitor')]
        self.au.combo(self.au_id(kind), rows, run(['pactl', 'get-default-%s' % kind[:-1]], 3).strip())
        self.au.sensitive(self.au_id(kind), bool(rows))
        self.au.sensitive({'sinks': 6667, 'sources': 6668}[kind], bool(rows))      # no device, no volume

    @staticmethod
    def au_id(kind):
        return {'sinks': 6662, 'sources': 6663}[kind]

    def advanced(self):
        card = audioadv.card_of(self.dev_combos['sinks'].get_active_id() or '')
        if card:
            audioadv.Advanced(self, card, lambda: GLib.timeout_add(600, self.new_devices))

    def build_hardware(self):
        """The sound cards, and sound devices that give no card because something is wrong with them"""
        cards = re.findall(r'^ *(\d+) \[[^\]]*\]: .*? - (.*)$', read('/proc/asound/cards'), re.M)
        self.hw = hardware_page(self, [name for _n, name in cards], KIND, 'audio-card', '(Generic audio)',
                                lambda devs, i: hwinfo.by_card(devs, cards[i][0]) if i < len(cards) else None,
                                lambda devs: [d for d in devs if d.cls == KIND and d.status not in ('ok', 'nodriver')],
                                lambda _i, name: sounddev.open_for(self, name, lambda: GLib.timeout_add(600, self.new_devices)))
        self.hw_view = self.dev_view

    def new_devices(self):
        """Another speaker setup: other devices"""
        was = self.apply.get_sensitive()
        for kind in self.dev_combos:
            self.fill_devices(kind)
        self.apply.set_sensitive(was)
        return False

    # events ----------------------------------------------------------------
    def fill_events(self):
        if not self.ev_store.get_iter_first():
            parent = None
            for name, sid in cpl.SOUND_EVENTS:
                if sid is None:
                    parent = self.ev_store.append(None, ['paneless-sounds', name, ''])
                else:
                    self.ev_store.append(parent, ['', name, sid])
            self.ev_view.expand_all()

        def mark(m, _path, it):
            if m[it][2]:
                m[it][0] = 'audio-speakers' if self.sounds[m[it][2]] else ''
        self.ev_store.foreach(mark)
        self.on_event()

    def event(self):
        m, it = self.ev_view.get_selection().get_selected()
        return m[it][2] if it else ''

    def on_event(self):
        sid = self.event()
        f = self.sounds.get(sid, '')
        self.current = f
        self.loading = True
        self.name.remove_all()
        self.name.append('', NONE)
        for p in ([f] if f and f not in self.media else []) + self.media:
            self.name.append(p, os.path.basename(p))
        self.name.set_active_id(f if sid else None)
        if not sid:
            self.name.set_active(-1)
            self.name.get_child().set_text('')
        self.loading = False
        for cid in (6681, 8971, 8973):
            self.sp.sensitive(cid, bool(sid))
        self.play.set_sensitive(bool(f))
        tid = self.scheme.get_active_id() or ''
        self.sp.sensitive(8964, tid.startswith('paneless-'))

    def put(self, path):
        """The selected event gets this sound; the scheme is a changed one now."""
        sid = self.event()
        if not sid or self.sounds[sid] == path:
            return
        self.sounds[sid] = path
        self.loading = True
        tid = self.scheme.get_active_id()
        if tid is None or not self.scheme_is(tid):
            self.fill_schemes(CURRENT)
        self.loading = False
        self.fill_events()
        self.changed()

    def on_name(self, *_):
        if not self.loading and self.name.get_active_id() is not None:
            self.put(self.name.get_active_id())

    def typed(self, *_):
        """A file name typed into the Name box."""
        t = self.name.get_child().get_text().strip()
        sid = self.event()
        if self.loading or not sid or t == (os.path.basename(self.sounds[sid]) or NONE):
            return True
        if t in ('', NONE):
            self.put('')
            return True
        path = next((c for c in (os.path.expanduser(t), os.path.join(MEDIA, t), os.path.join(MEDIA, t + '.wav'))
                     if os.path.isabs(c) and os.path.isfile(c)), '')
        if path and is_wave(path):
            self.put(path)
        else:
            self.on_event()                         # back to the event's sound
            GLib.idle_add(lambda: message(self, S('mmsys', 6171, 'The file %s is not a valid sound file.') % t) and False)
        return True

    def browse(self):
        m, it = self.ev_view.get_selection().get_selected()
        d = Gtk.FileChooserDialog(title=S('mmsys', 6144, 'Browse for %s sound') % m[it][1], transient_for=self, action=Gtk.FileChooserAction.OPEN)
        d.add_buttons('Cancel', Gtk.ResponseType.CANCEL, '_Open', Gtk.ResponseType.ACCEPT)
        f = Gtk.FileFilter(); f.set_name('Sounds (*.wav)'); f.add_pattern('*.wav'); f.add_pattern('*.WAV'); d.add_filter(f)
        d.set_current_folder(os.path.dirname(self.current) if self.current else MEDIA)
        path = d.get_filename() if d.run() == Gtk.ResponseType.ACCEPT else None
        d.destroy()
        if path and is_wave(path):
            self.put(path)
        elif path:
            message(self, S('mmsys', 6171, 'The file %s is not a valid sound file.') % os.path.basename(path))

    # -----------------------------------------------------------------------
    def save(self):
        tid = self.scheme.get_active_id()
        if tid is None:                             # changed events without a scheme name
            write_theme(CURRENT, 'Current', self.sounds)
            self.themes = cpl.sound_themes()
        # the framework stores the scheme, the taskbar icon and the preferred devices
        real, self.scheme = self.scheme, Chosen(CURRENT if tid is None else tid)
        try:
            super().save()
        finally:
            self.scheme = real
        now = self.au.check(6665)
        if self.only is not None and now != self.only and not DRY:
            preferred_only(now)
            self.only = now
        if not DRY and GLib.find_program_in_path('gsettings'):
            spawn(['gsettings', 'set', 'org.mate.sound', 'theme-name', CURRENT if tid is None else tid or STOCK])


class Chosen:
    def __init__(self, tid):
        self.tid = tid

    def get_active_id(self):
        return self.tid


def show(tab=''):
    s = SoundsProperties2()
    fit_sheet(s)
    pick_tab(s, tab)
    return s
