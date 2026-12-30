#!/usr/bin/python3
"""dxdiag: DirectX Diagnostic Tool (dxdiag.exe, dialogs 101 to 109).

Everything it shows is asked from the system: the display from glxinfo and xrandr, the sound from PipeWire, the input devices from the
kernel, and the files behind DirectDraw, Direct3D and DirectSound from the disk.  "Test DirectSound" plays a sound, "Test
DirectDraw" and "Test Direct3D" draw (dxtest.py).  Switching the acceleration off and overriding the refresh rate have no counterpart that is safe to change: greyed.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import gi  # noqa: E402

gi.require_version('Gtk', '3.0')
from gi.repository import Gtk  # noqa: E402

import dxtest  # noqa: E402
import snap_sysinfo  # noqa: E402
import tpl  # noqa: E402
import w2kicons  # noqa: E402
import w2kui  # noqa: E402

VERSION = 'DirectX 7.0 (4.07.00.0700)'
LIB = '/usr/lib/x86_64-linux-gnu/'
# the Windows name and the file that does its work here
FILES = (('ddraw.dll', 'libdrm.so.2'), ('d3dim.dll', 'libGL.so.1'), ('d3dim700.dll', 'libGLX_mesa.so.0'), ('d3dramp.dll', 'libEGL.so.1'),
         ('d3drm.dll', 'libvulkan.so.1'), ('dsound.dll', 'libpipewire-0.3.so.0'), ('dmusic.dll', 'libasound.so.2'), ('dinput.dll', 'libinput.so.10'),
         ('dplayx.dll', 'libSDL2-2.0.so.0'))
BANK = '/usr/share/sounds/sf2/default-GM.sf2'              # the sounds of the General MIDI instruments
OPTIONAL = {'dplayx.dll', 'd3drm.dll'}


def out(*cmd, timeout=15):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=dict(os.environ, LC_ALL='C.UTF-8')).stdout
    except (OSError, subprocess.SubprocessError):
        return ''


def grab(pat, text, default='n/a'):
    m = re.search(pat, text, re.M)
    return m.group(1).strip() if m else default


def number(version):
    """1:26.0.8-1ubuntu0.3 -> 26.00.08"""
    n = re.findall(r'\d+', version.split(':')[-1].split('-')[0])[:4]
    return '.'.join('%02d' % int(x) if i else x for i, x in enumerate(n)) or 'n/a'


def files():
    rows, missing = [], []
    for name, lib in FILES:
        path = os.path.realpath(LIB + lib)
        try:
            st = os.stat(path)
        except OSError:
            if name not in OPTIONAL:
                missing.append(name)
            continue
        ver = re.search(r'\.so\.(.+)$', path)
        rows.append([name, number(ver.group(1)) if ver else 'n/a', 'Final Retail', 'English', '%s %s' % (w2kui.win_date(time.localtime(st.st_mtime)),
                    w2kui.win_time(time.localtime(st.st_mtime))), w2kui.fmt_int(st.st_size)])
    note = ''.join('The file %s is missing!\n' % m for m in missing) or 'No problems found.\n'
    return rows, note


def display():
    glx, mode = out('glxinfo', '-B'), out('xrandr', '--current')
    chip = grab(r'^ *Device: (.+?)(?: \(0x\w+\))?$', glx)
    soft = 'llvmpipe' in chip or 'softpipe' in chip
    accel = 'Not Available' if soft or not glx else 'Enabled' if 'direct rendering: Yes' in glx else 'Not Available'
    name = maker = ''
    for d in sorted(os.listdir('/sys/bus/pci/devices')) if os.path.isdir('/sys/bus/pci/devices') else []:
        p = '/sys/bus/pci/devices/%s/' % d
        try:
            with open(p + 'class') as f:
                if not f.read().startswith('0x03'):
                    continue
            line = out('lspci', '-vmm', '-s', d)
            name, maker = grab(r'^Device:\s*(.+)$', line), grab(r'^Vendor:\s*(.+)$', line)
            driver = os.path.basename(os.path.realpath(p + 'driver'))
            break
        except OSError:
            pass
    else:
        driver = ''
    m = re.search(r'^(\S+) connected', mode, re.M)
    res = re.search(r'(\d+) x (\d+)', grab(r'(current \d+ x \d+)', mode, ''))
    hz = grab(r'\s(\d+)\.\d+\*', mode, '')
    screen = {'eDP': 'Digital Flat Panel', 'LVDS': 'Digital Flat Panel'}.get(re.sub(r'[-\d].*', '', m.group(1)), 'Plug and Play Monitor') if m else 'n/a'
    note = ('No problems found.\n' if accel == 'Enabled' else 'Direct3D has no hardware acceleration here: the processor draws everything.\n')
    return {'name': name or 'n/a', 'maker': maker or 'n/a', 'chip': 'Software' if soft else chip, 'dac': 'Internal',
            'memory': grab(r'^ *Video memory: (\d+)MB', glx, '') and grab(r'^ *Video memory: (\d+)MB', glx) + '.0 MB' or 'n/a',
            'mode': '%s x %s (32 bit)%s' % (*res.groups(), ' (%sHz)' % hz if hz else '') if res else 'n/a', 'monitor': screen,
            'driver': driver + '.sys' if driver else 'n/a', 'version': number(grab(r'Mesa (\d[\w.]+)', glx, '')), 'accel': accel, 'note': note}


def sound():
    try:
        nodes = json.loads(out('pw-dump'))
    except ValueError:
        nodes = []
    default = grab(r'^\s*node\.name = "(.+?)"', out('wpctl', 'inspect', '@DEFAULT_AUDIO_SINK@'), '')
    res = []
    for n in nodes:
        p = (n.get('info') or {}).get('props') or {}
        if p.get('media.class') == 'Audio/Sink':
            dev = next(((d.get('info') or {}).get('props') or {} for d in nodes if d.get('id') == p.get('device.id')), {})
            res.append({'name': p.get('node.description') or p.get('node.name', ''), 'node': p.get('node.name', ''),
                        'id': '%s\\%s' % (str(dev.get('device.bus', 'pci')).upper(), p.get('alsa.id') or dev.get('alsa.card', '')),
                        'vendor': str(dev.get('device.vendor.id', 'n/a')), 'product': str(dev.get('device.product.id', 'n/a')),
                        'type': 'WDM' if 'alsa' in p.get('factory.name', '') else 'Emulated',
                        'driver': (p.get('alsa.driver_name') or 'n/a') + ('.sys' if p.get('alsa.driver_name') else ''),
                        'provider': dev.get('device.vendor.name') or 'n/a'})
    res.sort(key=lambda s: s['node'] != default)
    return res


def inputs():
    devs, drivers = [], []
    try:
        with open('/proc/bus/input/devices', encoding='utf-8', errors='replace') as f:
            blocks = f.read().split('\n\n')
    except OSError:
        blocks = []
    for b in blocks:
        name, hand = grab(r'^N: Name="(.*)"', b, ''), grab(r'^H: Handlers=(.*)$', b, '')
        kind = 'Touch' if re.search('touch', name, re.I) else 'Mouse' if 'mouse' in hand else 'Joystick' if re.search(r'\bjs\d', hand) else \
            'Keyboard' if 'sysrq' in hand or 'leds' in hand else ''
        if not name or not kind:
            continue
        bus = {'0003': 'USB', '0005': 'Bluetooth', '0011': 'PS/2', '0018': 'I2C'}.get(grab(r'^I: Bus=(\w+)', b, ''), 'n/a')
        devs.append([name, kind, bus])
        drivers.append([bus, {'Keyboard': 'kbdclass.sys', 'Mouse': 'mouclass.sys', 'Joystick': 'hidgame.sys', 'Touch': 'mouclass.sys'}[kind],
                        'Vendor=%s Product=%s' % (grab(r'Vendor=(\w+)', b, ''), grab(r'Product=(\w+)', b, ''))])
    seen = []
    for d in drivers:
        if d not in seen:
            seen.append(d)
    return devs, seen


def system():
    s = dict(snap_sysinfo.summary())
    m = snap_sysinfo._meminfo()
    total, free = (m.get(a, 0) + m.get(b, 0) for a, b in (('MemTotal', 'SwapTotal'), ('MemAvailable', 'SwapFree')))    # as Windows counts it here: Task Manager's limit
    cpus = int(s.get('Logical Processors', 1))
    return {1030: '%s, %s' % (time.strftime('%A, %B ') + time.strftime('%d, %Y').lstrip('0'), w2kui.win_time(time.localtime())), 1031: s['System Name'],
            1032: 'Microsoft Windows 2000 Professional (5.0, Build 2195)', 1036: 'English (Regional Setting: %s)' % s.get('Locale', 'English'),
            1033: re.sub(r'\s+', ' ', grab(r'^model name\s*:(.*)$', snap_sysinfo._read('/proc/cpuinfo'), s['Processor'])) + (' (%d CPUs)' % cpus if cpus > 1 else ''), 1034: '%dMB RAM' % (m.get('MemTotal', 0) // 1024),
            1035: '%dMB used, %dMB available' % ((total - free) // 1024, free // 1024), 1037: VERSION}


def melody():
    """a short standard MIDI file: chords on the piano and a line above them"""
    ev = [(0, 0xC0, 0), (0, 0xC1, 73)]
    for bar, (root, third) in enumerate(((60, 4), (57, 3), (65, 4), (67, 4)) * 4):
        at = bar * 384
        for n in (root - 12, root, root + third, root + 7):
            ev += [(at, 0x90, n, 70), (at + 370, 0x80, n, 0)]
        for i, n in enumerate((12, 12 + third, 19, 12 + third)):
            ev += [(at + 96 * i, 0x91, root + n, 80), (at + 96 * i + 90, 0x81, root + n, 0)]
    ev.sort(key=lambda e: (e[0], e[1] & 0xF0 != 0x80))
    data, t = b'', 0
    for e in ev:
        d, t = e[0] - t, e[0]
        data += (bytes([0x80 | d >> 7, d & 127]) if d > 127 else bytes([d])) + bytes(e[1:])
    data += b'\0\xff\x2f\0'
    return b'MThd\0\0\0\6\0\0\0\1\0\x60MTrk' + len(data).to_bytes(4, 'big') + data


class Dx(Gtk.Window):
    def __init__(self):
        super().__init__(title='DirectX Diagnostic Tool')
        self.set_icon_list(w2kicons.window_icons('dxdiag'))
        self.set_position(Gtk.WindowPosition.CENTER)
        self.set_resizable(False)
        self.report, self.note = [], ''
        self.nb = Gtk.Notebook()
        main = tpl.DlgPage('dxdiag', 101, custom={1002: lambda _c: self.nb})
        self.add(main)
        self.main = main
        main.click(1000, self.next)
        main.click(1001, self.save)
        main.click(1055, self.destroy)
        main.on(1085, 'clicked', lambda *_: show_help())
        self.system_page()
        self.files_page()
        self.display_page()
        for i, s in enumerate(sound() or [None]):
            self.sound_page(s, i)
        self.music_page()
        self.input_page()
        self.help_page()
        self.nb.connect('switch-page', lambda _n, _p, i: main.sensitive(1000, i < self.nb.get_n_pages() - 1))
        self.connect('destroy', Gtk.main_quit)
        self.connect('key-press-event', lambda _w, e: self.destroy() if e.keyval == 0xff1b else None)

    def page(self, number_, title, custom=None):
        self.flush()
        self.report.append('%s\n%s' % (title, '-' * len(title)))
        p = tpl.DlgPage('dxdiag', number_, custom=custom)
        self.nb.append_page(p, Gtk.Label(label=title))
        return p

    def flush(self):
        """The notes stand at the end of a page's part of the saved text"""
        self.report.append('%25s %s\n' % ('Notes:', self.note) if self.note else '')
        self.note = ''

    def fill(self, p, values):
        for cid, v in values.items():
            p.text(cid, v)
            y = p.ctrl[cid].y
            label = next((c.text for c in p.ctrls if c.cls.upper() == 'STATIC' and c.id in (-1, 65535) and abs(c.y - y) < 3 and c.x < p.ctrl[cid].x
                          and p.ctrl[cid].x - c.x < 190), '')
            self.report.append('%25s %s' % (label, v))

    def notes(self, text):
        def build(_c):
            tv = Gtk.TextView(editable=False, wrap_mode=Gtk.WrapMode.WORD, left_margin=2)
            tv.get_buffer().set_text(text)
            self.note = text.strip()
            return w2kui.white_scroller(tv)
        return build

    @staticmethod
    def table(columns, rows):
        def build(_c):
            m = Gtk.ListStore(*[str] * len(columns))
            tv = Gtk.TreeView(model=m)
            for i, (t, w) in enumerate(columns):
                c = Gtk.TreeViewColumn(t, Gtk.CellRendererText(), text=i)
                c.set_sizing(Gtk.TreeViewColumnSizing.FIXED)
                c.set_fixed_width(w)
                c.set_resizable(True)
                c.set_sort_column_id(i)
                tv.append_column(c)
            for r in rows:
                m.append(r)
            return w2kui.white_scroller(tv)
        return build

    def lines(self, columns, rows):
        for r in rows:
            self.report.append('  ' + ', '.join('%s: %s' % (c[0], v) for c, v in zip(columns, r)))

    def system_page(self):
        p = self.page(102, 'System')
        self.fill(p, system())
        p.text(1056, 'DxDiag 5.00.2134.0001 Unicode')

    def files_page(self):
        rows, note = files()
        cols = [('Name', 90), ('Version', 90), ('Attributes', 90), ('Language', 70), ('Date', 140), ('Size', 80)]
        self.page(103, 'DirectX Files', {1003: self.table(cols, rows), 1008: self.notes(note)})
        self.lines(cols, rows)

    def display_page(self):
        d = display()
        note = d['note'] + ''.join('To test %s functionality, click the "Test %s" button above.\n' % (t, t) for t in ('DirectDraw', 'Direct3D'))
        p = self.page(106, 'Display', {1008: self.notes(note)})
        self.fill(p, {1015: d['name'], 1016: d['maker'], 1017: d['chip'], 1018: d['dac'], 1019: d['memory'], 1022: d['mode'], 1092: d['monitor'],
                      1042: d['driver'], 1041: d['version'], 1060: 'n/a', 1040: 'n/a', 1039: 'n/a', 1024: d['accel'], 1025: d['accel'], 1121: 'Not Available'})
        for cid in (1029, 1037, 1120):
            p.w[cid].set_label('Disable')
        lines = note.splitlines()

        def test(i, fn, *args):
            if p.w[1011].busy:
                return
            p.w[1011].busy = True                  # one test at a time
            res = fn(self, *args)
            p.w[1011].busy = False
            if res is None:
                return
            lines[i] = '%s test results: %s' % (('DirectDraw', 'Direct3D')[i + 2], res)
            p.w[1008].get_child().get_buffer().set_text('\n'.join(lines) + '\n')
            self.report[:] = [x.replace(before[i], lines[i]) for x in self.report]
            before[i] = lines[i]
        before = list(lines)
        p.w[1011].busy = False
        p.click(1011, lambda: test(-2, dxtest.directdraw))
        p.click(1038, lambda: test(-1, dxtest.direct3d, d['accel'] == 'Enabled'))

    def sound_page(self, s, i):
        s = s or dict.fromkeys(('name', 'id', 'vendor', 'product', 'type', 'driver', 'provider', 'node'), 'n/a')
        found = s['name'] != 'n/a'
        p = self.page(108, 'Sound' if i == 0 else 'Sound %d' % (i + 1),
                      {1008: self.notes('To test DirectSound functionality, click the "Test DirectSound" button above.\n' if found else 'No sound card was found.\n')})
        self.fill(p, {1044: s['name'], 1093: s['id'], 1095: s['vendor'], 1096: s['product'], 1094: s['type'], 1042: s['driver'], 1041: 'n/a', 1060: 'n/a',
                      1097: 'n/a', 1098: s['provider']})
        p.text(1117, 'Full')
        p.w[1116].set_range(0, 3)
        p.w[1116].set_value(3)
        p.sensitive(1116, False)
        if found:
            p.click(1013, lambda *_: self.test_sound(p, s))

    def test_sound(self, p, s):
        if w2kui.msgbox(self, 'This will test DirectSound on this device by playing a sound effect using several different audio formats.  Okay to proceed?',
                        'DirectX Diagnostic Tool', None, ('_Yes', '_No'), 0) != 0:
            return
        import math
        import struct
        import tempfile
        import wave
        result = 'All tests were successful.'
        for chan, bits, rate in ((1, 8, 22050), (1, 16, 22050), (2, 16, 44100)):
            with tempfile.NamedTemporaryFile(suffix='.wav') as f:
                with wave.open(f, 'wb') as w:
                    w.setnchannels(chan)
                    w.setsampwidth(bits // 8)
                    w.setframerate(rate)
                    fade = [min(1, (rate - t) / rate * 4) * .3 * math.sin(2 * math.pi * 660 * t / rate) for t in range(rate)]
                    w.writeframes(b''.join((struct.pack('<h', int(v * 32767)) if bits == 16 else bytes([int(v * 127) + 128])) * chan for v in fade))
                f.flush()
                out('pw-play', '--target', s['node'], f.name, timeout=10)
            text = 'That sound was:\n\n%s, %d-bit %dKhz, from a software buffer.\n\nDid you hear the sound play?' % ('Stereo' if chan == 2 else 'Mono', bits, rate // 1000)
            if w2kui.msgbox(self, text, 'DirectX Diagnostic Tool', None, ('_Yes', '_No'), 0) != 0:
                result = 'Failure: the sound was not heard.'
                break
        p.w[1008].get_child().get_buffer().set_text('DirectSound test results: ' + result + '\n')

    def music_page(self):
        """The synthesizer that Media Player plays .mid files with; it runs only while it plays"""
        bank = os.path.realpath(BANK)
        have = os.path.exists(bank) and shutil.which('fluidsynth')
        name = 'Microsoft Synthesizer'
        cols = [('Description', 200), ('Type', 80), ('Supports DLS', 80), ('External', 60), ('In/Out', 60), ('Default Port', 80)]
        rows = [[name, 'Software', 'Yes', 'No', 'Output', 'Yes']] if have else []
        note = 'To test DirectMusic functionality, click the "Test DirectMusic" button above.\n' if have else 'No DirectMusic ports were found.\n'
        p = self.page(117, 'Music', {1003: self.table(cols, rows), 1008: self.notes(note)})
        for r in rows:
            p.w[1091].append_text(r[0])
        p.w[1091].set_active(0)
        p.text(1087, 'C:\\WINNT\\System32\\drivers\\GM.DLS' if have else '')
        p.w[1087].set_editable(False)
        p.text(1123, 'Not Available')
        p.w[1122].set_label('_Disable')
        p.sensitive(1122, False)
        self.lines(cols, rows)
        if have:
            p.click(1088, lambda *_: self.test_music(p, name, bank))
        else:
            p.sensitive(1088, False)
            p.sensitive(1091, False)

    def test_music(self, p, name, bank):
        if w2kui.msgbox(self, "This will test DirectMusic using the '%s' music port.  Okay to proceed?" % name, 'DirectX Diagnostic Tool', None,
                        ('Yes', 'No'), 0) != 0:
            return
        import tempfile
        with tempfile.NamedTemporaryFile(suffix='.mid') as f:
            f.write(melody())
            f.flush()
            try:
                player = subprocess.Popen(['fluidsynth', '-q', '-i', '-n', '-a', 'pulseaudio', bank, f.name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except OSError:
                player = None
            w2kui.msgbox(self, 'You should hear some music playing.  Click OK to continue.', 'DirectX Diagnostic Tool', None)
            bad = player is None or player.poll() not in (None, 0)
            if player and player.poll() is None:
                player.terminate()
                player.wait()
        text = 'DirectMusic test results: ' + ('Failure at step 10 (Playing the segment): HRESULT = 0x80004005 (Unspecified error)' if bad else 'All tests were successful.')
        self.report[:] = [x.replace(p.said, text) for x in self.report] if hasattr(p, 'said') else [
            x.replace('To test DirectMusic functionality, click the "Test DirectMusic" button above.', text) for x in self.report]
        p.said = text
        p.w[1008].get_child().get_buffer().set_text(text + '\n')

    def input_page(self):
        devs, drivers = inputs()
        a, b = [('Device Name', 330), ('Usage', 90), ('Driver Name', 120)], [('Registry Key', 120), ('Driver Name', 150), ('DeviceID', 260)]
        self.page(109, 'Input', {1003: self.table(a, devs), 1004: self.table(b, drivers), 1008: self.notes('No problems found.\n' if devs else 'No input devices detected.\n')})
        self.lines(a, devs)
        self.lines(b, drivers)

    def help_page(self):
        p = self.page(107, 'More Help', {c: (lambda c_, n=c: self.shown(c_)) for c in (1057, 1119, 1059, 1010, 1012, 1058)})
        self.report.pop()
        for cid, args in ((1058, ('msinfo32',)), (1010, ('paneless-help',)), (1012, ('paneless-help',))):
            p.w[cid].set_sensitive(True)
            p.w[cid].connect('clicked', lambda _b, a=args: subprocess.Popen(a, start_new_session=True))
        p.sensitive(1084, False)

    @staticmethod
    def shown(c):
        """The lines of More Help start hidden in the template; the program shows the ones that apply"""
        text = c.text.replace('&', '_')
        return Gtk.Button.new_with_mnemonic(text) if c.cls.upper() == 'BUTTON' else Gtk.Label(label=c.text, xalign=0, yalign=.5, wrap=True, max_width_chars=1)

    def next(self, *_):
        self.nb.set_current_page(self.nb.get_current_page() + 1)

    def save(self, *_):
        d = Gtk.FileChooserDialog(title='Save As', transient_for=self, action=Gtk.FileChooserAction.SAVE)
        d.add_buttons('Cancel', Gtk.ResponseType.CANCEL, '_Save', Gtk.ResponseType.OK)
        d.set_do_overwrite_confirmation(True)
        f = Gtk.FileFilter()
        f.set_name('Text File (*.txt)')
        f.add_pattern('*.txt')
        d.add_filter(f)
        d.set_current_name('DxDiag.txt')
        path = d.get_filename() if d.run() == Gtk.ResponseType.OK else None
        d.destroy()
        if path:
            try:
                with open(path, 'w', newline='\r\n', encoding='utf-8') as fh:
                    fh.write('\n'.join(self.report) + '\n')
            except OSError as e:
                w2kui.msgbox(self, 'Problem saving file\n%s' % (e.strerror or e), 'DirectX Diagnostic Tool', None)


def show_help():
    subprocess.Popen(['paneless-help'], start_new_session=True)


def main():
    w = Dx()
    w.show_all()
    Gtk.main()

