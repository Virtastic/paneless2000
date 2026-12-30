#!/usr/bin/python3
"""Offline tests of Sound Recorder's sample handling: files in a temporary folder only, no audio device, no GTK."""
import array, importlib.util, math, os, struct, sys, tempfile, wave
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sp = importlib.util.spec_from_file_location("sndwave", os.path.join(HERE, "../rootfs/usr/lib/paneless-accessories/w2k/sndwave.py"))
m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
S = m.Sound
n = bad = 0


def ok(what, cond):
    global n, bad
    n += 1
    if not cond:
        bad += 1
        print("FAIL", what)


def tone(rate, ch, secs=1.0, f=440, amp=12000):
    return array.array("h", (int(amp * math.sin(2 * math.pi * f * i / rate)) for i in range(int(rate * secs)) for _ in range(ch)))


with tempfile.TemporaryDirectory() as d:
    p = os.path.join(d, "a.wav")
    for rate in (8000, 11025, 22050, 44100, 48000):
        for ch in (1, 2):
            for width in (1, 2):
                s = S(rate, ch, width, tone(rate, ch))
                s.save(p); t = S.load(p)
                ok("format kept %s" % (s.format,), t.format == s.format and len(t) == len(s) == rate)
                ok("samples kept", all(abs(a - b) < (256 if width == 1 else 1) for a, b in zip(s.data, t.data)))
                t.save(p)
                ok("second save identical", S.load(p).data == t.data)
    # 24 bit is read, and marked so Save asks for a name
    with wave.open(p, "wb") as w:
        w.setnchannels(2); w.setsampwidth(3); w.setframerate(44100); w.writeframes(b"\x01\x34\x12" * 2 + b"\xff\xff\xff" * 2)
    t = S.load(p); ok("24 bit", list(t.data) == [0x1234, 0x1234, -1, -1] and t.lossy and t.width == 2)
    # broken files
    for name, data, exc in (("empty", b"", m.NotWave), ("text", b"hello world, not a wave", m.NotWave),
                            ("mp3 in riff", b"RIFF\x24\0\0\0WAVEfmt \x10\0\0\0\x55\0\1\0\x44\xac\0\0\0\0\0\0\1\0\0\0data\0\0\0\0", m.Unsupported),
                            ("cut header", b"RIFF\x24\0\0\0WAVEfm", m.NotWave)):
        open(p, "wb").write(data)
        try:
            S.load(p); ok(name, False)
        except exc:
            ok(name, True)
        except Exception as e:
            ok("%s: %r" % (name, e), type(e) is m.Unsupported)
    # cut data chunk: what is there is read
    s = S(8000, 2, 2, tone(8000, 2)); s.save(p); raw = open(p, "rb").read(); open(p, "wb").write(raw[:-1003])
    t = S.load(p); ok("cut data", 0 < len(t) < 8000 and len(t.data) % 2 == 0)
    # copyright
    info = b"INFO" + b"ICOP" + struct.pack("<I", 6) + b"(C) X\0"
    s.save(p); raw = open(p, "rb").read(); open(p, "wb").write(raw + b"LIST" + struct.pack("<I", len(info)) + info)
    ok("copyright", S.load(p).copyright == "(C) X")
    # a failed save leaves the old file and no litter
    s.save(p); before = open(p, "rb").read(); w = S.write
    S.write = lambda self, f: (_ for _ in ()).throw(OSError(28, "No space left"))
    try:
        s.save(p); ok("failed save raises", False)
    except OSError:
        ok("failed save raises", True)
    S.write = w
    ok("old file kept", open(p, "rb").read() == before and sorted(os.listdir(d)) == ["a.wav"])
    os.chmod(p, 0o640); s.save(p); ok("mode kept", os.stat(p).st_mode & 0o777 == 0o640)
    ln = os.path.join(d, "l.wav"); os.symlink(p, ln); s.save(ln); ok("link kept", os.path.islink(ln)); os.unlink(ln)

for ch in (1, 2):
    mk = lambda *v: S(100, ch, 2, array.array("h", [x for x in v for _ in range(ch)]))
    fr = lambda s: list(s.data[::ch])
    a = mk(1, 2, 3, 4); ok("insert", a.insert(2, mk(8, 9)) == 4 and fr(a) == [1, 2, 8, 9, 3, 4])
    a = mk(1, 2, 3); a.mix(2, mk(10, 20)); ok("mix past the end", fr(a) == [1, 2, 13, 20])
    a = mk(30000, -30000); a.mix(0, mk(30000, -30000)); ok("mix clips", fr(a) == [32767, -32768])
    a = mk(1, 2, 3, 4); a.overwrite(1, mk(9, 9).data); ok("record over", fr(a) == [1, 9, 9, 4])
    a = mk(1, 2); a.overwrite(2, mk(5, 6, 7).data); ok("record at the end", fr(a) == [1, 2, 5, 6, 7])
    a = mk(1, 2); a.overwrite(1, mk(5, 6, 7).data); ok("record across the end", fr(a) == [1, 5, 6, 7])
    a = mk(1, 2, 3, 4); a.delete_before(1); ok("delete before", fr(a) == [2, 3, 4])
    a.delete_after(1); ok("delete after", fr(a) == [2])
    a = mk(100, -100, 32000); a.volume(1.25); ok("louder", fr(a) == [125, -125, 32767])
    a = mk(1, 2, 3, 4, 5); a.faster(); ok("faster", fr(a) == [1, 3, 5])
    a = mk(0, 10, 20); a.slower(); ok("slower", fr(a) == [0, 5, 10, 15, 20, 20])
    a = mk(1, 2, 3); a.reverse(); ok("reverse", fr(a) == [3, 2, 1])
    a = mk(*([1000] + [0] * 60)); a.echo(); ok("echo", fr(a)[0] == 1000 and fr(a)[20] == 500 and fr(a)[40] == 250 and fr(a)[21] == 0)
    e = mk(); [f() for f in (e.reverse, e.faster, e.slower, e.echo)]; e.volume(2); ok("empty effects", len(e) == 0)
# stereo channels never swap
a = S(100, 2, 2, array.array("h", [1, -1, 2, -2, 3, -3]))
for f in (a.reverse, a.faster, a.slower):
    f(); ok("channels " + f.__name__, all(x > 0 > y for x, y in zip(a.data[::2], a.data[1::2])))
# conversion keeps length and pitch
s = S(44100, 2, 2, tone(44100, 2))
for r, c, w in ((22050, 1, 1), (8000, 1, 2), (48000, 2, 2), (11025, 2, 1), (44100, 1, 2)):
    t = s.convert(r, c, w); x = t.data[::c]
    cross = sum(1 for p, q in zip(x, x[1:]) if p < 0 <= q)
    ok("convert %s: %d frames, %d Hz" % ((r, c, w), len(t), cross), abs(len(t) - r) <= 1 and abs(cross - 440) <= 2 and t.format == (r, c, w))
ok("convert empty", len(S().convert(8000, 2, 1)) == 0)
ok("source untouched", s.format == (44100, 2, 2) and len(s) == 44100)
ok("describe", S(22050, 1, 1).describe() == "PCM 22.050 kHz, 8 Bit, Mono" and S(8000, 2, 2).describe() == "PCM 8.000 kHz, 16 Bit, Stereo")
print("%d checks, %d failed" % (n, bad))
sys.exit(bool(bad))
