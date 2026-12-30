#!/usr/bin/python3
"""wine-midi - "Microsoft GS Wavetable SW Synth" for Windows programs: the music of games and .mid files.

  wine-midi.py WINESERVER

Wine passes MIDI on to the ports of the system, and on a computer without a MIDI keyboard nobody listens there: silence.
This offers such a port (Wine reads the list when a program asks for MIDI for the first time) and plays what arrives with the
sound font the Media Player uses. The synthesizer is loaded when a program opens the port and is gone a few seconds after it
was closed; until then this sleeps in the kernel. Started by paneless-wine with a Windows program, one per user; it ends with
the last Windows program.
"""
import ctypes as C, fcntl, os, select, subprocess, sys, time

NAME = b'Microsoft GS Wavetable SW Synth'
FONTS = ('/usr/share/sounds/sf2/TimGM6mb.sf2', '/usr/share/sounds/sf2/default-GM.sf2', '/usr/share/sounds/sf2/FluidR3_GM.sf2')
REST = 5.0                      # seconds the synthesizer stays after the last program has closed the port
NOTEON, NOTEOFF, KEYPRESS, CONTROL, PROGRAM, CHANPRESS, BEND, JOIN, LEAVE, SYSEX = 6, 7, 8, 10, 11, 12, 13, 66, 67, 130

font = next((f for f in FONTS if os.path.exists(f)), None)
lock = open(os.path.join(os.environ.get('XDG_RUNTIME_DIR') or '/tmp', 'paneless-wine-midi-%d' % os.getuid()), 'w')
try:
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    A, F = C.CDLL('libasound.so.2'), C.CDLL('libfluidsynth.so.3')
except OSError:                 # one is there already, or no synthesizer in this system
    sys.exit(0)
if not font:
    sys.exit(0)


class Ext(C.Structure):         # packed in the C header: the pointer follows the length directly
    _fields_ = [('len', C.c_uint), ('ptr', C.c_ubyte * 8)]


class Data(C.Union):
    _fields_ = [('b', C.c_ubyte * 12), ('i', C.c_int * 3), ('ext', Ext)]


class Event(C.Structure):
    _fields_ = [('type', C.c_ubyte), ('flags', C.c_ubyte), ('tag', C.c_ubyte), ('queue', C.c_ubyte), ('time', C.c_uint * 2),
                ('source', C.c_ubyte * 2), ('dest', C.c_ubyte * 2), ('data', Data)]


class PollFd(C.Structure):
    _fields_ = [('fd', C.c_int), ('events', C.c_short), ('revents', C.c_short)]


P, I, S = C.c_void_p, C.c_int, C.c_char_p
for lib, name, res, args in (
        (F, 'new_fluid_settings', P, []), (F, 'new_fluid_synth', P, [P]), (F, 'new_fluid_audio_driver', P, [P, P]),
        (F, 'delete_fluid_settings', None, [P]), (F, 'delete_fluid_synth', None, [P]), (F, 'delete_fluid_audio_driver', None, [P]),
        (F, 'fluid_settings_setstr', I, [P, S, S]), (F, 'fluid_settings_setint', I, [P, S, I]),
        (F, 'fluid_settings_setnum', I, [P, S, C.c_double]), (F, 'fluid_synth_sfload', I, [P, S, I]),
        (F, 'fluid_synth_noteon', I, [P, I, I, I]), (F, 'fluid_synth_noteoff', I, [P, I, I]), (F, 'fluid_synth_cc', I, [P, I, I, I]),
        (F, 'fluid_synth_program_change', I, [P, I, I]), (F, 'fluid_synth_channel_pressure', I, [P, I, I]),
        (F, 'fluid_synth_pitch_bend', I, [P, I, I]), (F, 'fluid_synth_key_pressure', I, [P, I, I, I]),
        (F, 'fluid_synth_system_reset', I, [P]), (F, 'fluid_synth_sysex', I, [P, S, I, P, P, P, I]),
        (F, 'fluid_set_log_function', P, [I, P, P]),
        (A, 'snd_seq_open', I, [C.POINTER(P), S, I, I]), (A, 'snd_seq_set_client_name', I, [P, S]),
        (A, 'snd_seq_create_simple_port', I, [P, S, C.c_uint, C.c_uint]),
        (A, 'snd_seq_poll_descriptors', I, [P, C.POINTER(PollFd), C.c_uint, C.c_short]),
        (A, 'snd_seq_event_input', I, [P, C.POINTER(C.POINTER(Event))])):
    f = getattr(lib, name)
    f.restype, f.argtypes = res, args


class Synth:
    """The synthesizer, there only while somebody plays."""
    settings = syn = out = None

    def start(self):
        if self.syn:
            return
        for level in range(5):
            F.fluid_set_log_function(level, None, None)
        s = self.settings = F.new_fluid_settings()
        F.fluid_settings_setstr(s, b'audio.driver', b'pulseaudio')
        F.fluid_settings_setstr(s, b'synth.midi-bank-select', b'gs')
        F.fluid_settings_setint(s, b'synth.dynamic-sample-loading', 1)
        F.fluid_settings_setint(s, b'audio.period-size', 512)
        F.fluid_settings_setnum(s, b'synth.gain', 0.6)
        self.syn = F.new_fluid_synth(s)
        F.fluid_synth_sfload(self.syn, os.fsencode(font), 1)
        self.out = F.new_fluid_audio_driver(s, self.syn)

    def stop(self):
        if self.syn:
            if self.out:
                F.delete_fluid_audio_driver(self.out)
            F.delete_fluid_synth(self.syn)
            F.delete_fluid_settings(self.settings)
        self.settings = self.syn = self.out = None

    def play(self, e):
        t, b, i, s = e.type, e.data.b, e.data.i, self.syn
        if t == NOTEON and b[2]:
            F.fluid_synth_noteon(s, b[0], b[1], b[2])
        elif t in (NOTEON, NOTEOFF):
            F.fluid_synth_noteoff(s, b[0], b[1])
        elif t == KEYPRESS:
            F.fluid_synth_key_pressure(s, b[0], b[1], b[2])
        elif t == CONTROL:
            F.fluid_synth_cc(s, b[0], i[1], i[2])
        elif t == PROGRAM:
            F.fluid_synth_program_change(s, b[0], i[2])
        elif t == CHANPRESS:
            F.fluid_synth_channel_pressure(s, b[0], i[2])
        elif t == BEND:
            F.fluid_synth_pitch_bend(s, b[0], i[2] + 8192)
        elif t == SYSEX:
            n, where = e.data.ext.len, int.from_bytes(bytes(e.data.ext.ptr), sys.byteorder)
            d = C.string_at(where, n) if where and n else b''
            if d[:1] == b'\xf0' and d[-1:] == b'\xf7':
                F.fluid_synth_sysex(s, d[1:-1], n - 2, None, None, None, 0)


seq = P()
if A.snd_seq_open(C.byref(seq), b'default', 2, 1) < 0:              # input, without waiting
    sys.exit(0)
A.snd_seq_set_client_name(seq, NAME)
# may be written to and subscribed; MIDI, GM, GS, sample synthesizer in software (not the type SYNTH: Wine sends such a port nothing)
if A.snd_seq_create_simple_port(seq, NAME, 1 << 1 | 1 << 6, 1 << 1 | 1 << 2 | 1 << 3 | 1 << 12 | 1 << 17 | 1 << 18) < 0:
    sys.exit(0)
pfd = PollFd()
A.snd_seq_poll_descriptors(seq, C.byref(pfd), 1, select.POLLIN)

synth, users, since = Synth(), 0, 0.0
end, born = None, time.monotonic()
e = C.POINTER(Event)()
while True:
    if not end and time.monotonic() - born > 2:     # the program that starts us also starts the Wine server
        end = subprocess.Popen([sys.argv[1], '-w'], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    wait = 2.1 if not end else None if users or not synth.syn else max(0, REST - (time.monotonic() - since))
    ready = select.select([pfd.fd] + ([end.stdout] if end else []), [], [], wait)[0]
    if end and end.stdout in ready:
        break
    if not ready and not end:
        continue
    if not ready:
        synth.stop()
        continue
    while A.snd_seq_event_input(seq, C.byref(e)) >= 0:
        ev = e.contents
        if ev.type == JOIN:
            users += 1
            synth.start()
        elif ev.type == LEAVE:
            users, since = max(0, users - 1), time.monotonic()
            if not users and synth.syn:
                F.fluid_synth_system_reset(synth.syn)
        else:
            if not synth.syn:
                synth.start()
                since = time.monotonic()
            synth.play(ev)
synth.stop()
