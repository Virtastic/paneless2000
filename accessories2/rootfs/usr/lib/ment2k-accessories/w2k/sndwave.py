"""Sound Recorder's sound: PCM samples with their own format (no GTK, no audio device; tests in accessories2/tools)."""
import errno
import array
import os
import struct
import sys
import tempfile
import wave

MAX, MIN = 32767, -32768


class NotWave(Exception):
    """Not a valid WAVE file."""


class Unsupported(Exception):
    """A WAVE file whose samples this module cannot read."""


def _le(a):
    if sys.byteorder != "little":
        a.byteswap()
    return a


def clip(v):
    return MAX if v > MAX else MIN if v < MIN else v


class Sound:
    """rate Hz, ch channels, width 1 or 2 bytes a sample in the file; data always holds 16-bit samples, interleaved.
    Every position and length counts frames (one sample of each channel)."""

    def __init__(self, rate=22050, ch=1, width=2, data=None):
        self.rate, self.ch, self.width = rate, ch, width
        self.data = data if data is not None else array.array("h")
        self.copyright = ""
        self.lossy = False                      # the file holds more than we keep: never overwrite it silently

    def __len__(self):
        return len(self.data) // self.ch

    @property
    def format(self):
        return self.rate, self.ch, self.width

    @property
    def size(self):
        return len(self.data) * self.width

    def copy(self):
        return Sound(self.rate, self.ch, self.width, array.array("h", self.data))

    def describe(self):
        return "PCM %d.%03d kHz, %d Bit, %s" % (self.rate // 1000, self.rate % 1000, self.width * 8,
                                                "Mono" if self.ch == 1 else "Stereo" if self.ch == 2 else
                                                "%d Channels" % self.ch)

    # -- files
    @classmethod
    def load(cls, path):
        with open(path, "rb") as f:
            head = f.read(12)
        if len(head) < 12 or head[:4] not in (b"RIFF", b"RIFX") or head[8:] != b"WAVE":
            raise NotWave(path)
        try:
            with wave.open(path, "rb") as w:
                ch, sw, rate, n = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
                raw = w.readframes(n)
        except wave.Error as e:
            raise Unsupported(str(e))
        except (EOFError, struct.error, RuntimeError):
            raise NotWave(path)
        if not ch or not rate or sw not in (1, 2, 3, 4):
            raise Unsupported("%d channels, %d Hz, %d bytes" % (ch, rate, sw))
        raw = raw[:len(raw) // (sw * ch) * sw * ch]
        a = array.array("h")
        if sw == 1:
            t = [(b - 128) * 256 for b in range(256)]
            a.extend(t[b] for b in raw)
        elif sw == 2:
            a.frombytes(raw)
            _le(a)
        else:                                    # 24/32 bit: the two high bytes
            hi = bytearray(len(raw) // sw * 2)
            hi[0::2], hi[1::2] = raw[sw - 2::sw], raw[sw - 1::sw]
            a.frombytes(bytes(hi))
            _le(a)
        s = cls(rate, ch, min(sw, 2), a)
        s.lossy = sw > 2
        s.copyright = _info(path)
        return s

    def save(self, path):
        """Written beside the target and moved over it, so a full disk or a crash never costs the old file."""
        path = os.path.realpath(path)
        if os.path.exists(path) and not os.access(path, os.W_OK):
            raise PermissionError(errno.EACCES, os.strerror(errno.EACCES), path)     # moving over it would replace a read-only file
        fd, tmp = tempfile.mkstemp(suffix=".tmp", prefix=".sndrec-", dir=os.path.dirname(path) or ".")
        try:
            with os.fdopen(fd, "wb") as f:
                self.write(f)
                f.flush()
                os.fsync(f.fileno())
            if os.path.exists(path):
                os.chmod(tmp, os.stat(path).st_mode & 0o7777)
            else:
                um = os.umask(0)
                os.umask(um)
                os.chmod(tmp, 0o666 & ~um)
            os.replace(tmp, path)
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise

    def write(self, f):
        with wave.open(f, "wb") as w:
            w.setnchannels(self.ch)
            w.setsampwidth(self.width)
            w.setframerate(self.rate)
            w.writeframes(self.pcm())

    def pcm(self):
        if self.width == 1:
            return bytes((v >> 8) + 128 for v in self.data)
        return _le(array.array("h", self.data)).tobytes()

    # -- format
    def convert(self, rate, ch, width):
        d = self.data
        if ch != self.ch:
            chans = [d[c::self.ch] for c in range(self.ch)]
            mono = chans[0] if self.ch == 1 else array.array("h", (sum(t) // self.ch for t in zip(*chans)))
            if ch == 1:
                d = mono
            else:
                src = chans if self.ch >= ch else [mono] * ch
                d = array.array("h", bytes(2 * ch * len(mono)))
                for c in range(ch):
                    d[c::ch] = src[c]
        if rate != self.rate and d:
            n = len(d) // ch
            m = max(1, n * rate // self.rate)
            out = array.array("h", bytes(2 * ch * m))
            for c in range(ch):
                out[c::ch] = _resample(d[c::ch], self.rate, rate, m)
            d = out
        elif d is self.data:
            d = array.array("h", d)
        if width == 1 and self.width == 2:
            d = array.array("h", ((v >> 8) * 256 for v in d))
        return Sound(rate, ch, width, d)

    def like(self, other):
        """This sound in other's format."""
        return self if self.format[:2] == other.format[:2] else self.convert(other.rate, other.ch, other.width)

    # -- edit; pos counts frames
    def insert(self, pos, other):
        o = other.like(self)
        self.data[pos * self.ch:pos * self.ch] = o.data
        return pos + len(o)

    def mix(self, pos, other):
        o, at = other.like(self).data, pos * self.ch
        n = min(len(o), len(self.data) - at)
        self.data[at:at + n] = array.array("h", (clip(a + b) for a, b in zip(self.data[at:at + n], o[:n])))
        self.data.extend(o[n:])

    def overwrite(self, pos, data):
        """Recording: replaces what is there from pos on and lengthens the sound when it runs out."""
        at = pos * self.ch
        self.data[at:at + len(data)] = data

    def delete_before(self, pos):
        del self.data[:pos * self.ch]

    def delete_after(self, pos):
        del self.data[pos * self.ch:]

    # -- effects
    def volume(self, f):
        self.data = array.array("h", (clip(int(v * f)) for v in self.data))

    def faster(self):
        n = (len(self) + 1) // 2
        out = array.array("h", bytes(2 * self.ch * n))
        for c in range(self.ch):
            out[c::self.ch] = self.data[c::self.ch][::2]
        self.data = out

    def slower(self):
        out = array.array("h", bytes(4 * len(self.data)))
        for c in range(self.ch):
            a = self.data[c::self.ch]
            b = array.array("h", bytes(4 * len(a)))
            b[0::2] = a
            b[1::2] = array.array("h", ((x + y) >> 1 for x, y in zip(a, a[1:] + a[-1:])))
            out[c::self.ch] = b
        self.data = out

    def echo(self):
        d = self.rate // 5 * self.ch
        out = self.data
        for i in range(d, len(out)):
            out[i] = clip(out[i] + out[i - d] // 2)

    def reverse(self):
        out = array.array("h", bytes(2 * len(self.data)))
        for c in range(self.ch):
            out[c::self.ch] = self.data[c::self.ch][::-1]
        self.data = out


def _resample(a, src, dst, m):
    n = len(a)
    if dst < src:                                # average what falls into each new sample
        lim = [min(n, i * src // dst) for i in range(m + 1)]
        return array.array("h", (sum(a[p:q]) // (q - p) if q > p else a[min(p, n - 1)] for p, q in zip(lim, lim[1:])))
    out = array.array("h", bytes(2 * m))
    for i in range(m):
        p, r = divmod(i * src, dst)
        x = a[min(p, n - 1)]
        out[i] = x + (a[min(p + 1, n - 1)] - x) * r // dst
    return out


def _info(path):
    """The ICOP (copyright) text of a RIFF INFO list, or ''."""
    try:
        with open(path, "rb") as f:
            f.seek(12)
            while True:
                h = f.read(8)
                if len(h) < 8:
                    return ""
                tag, n = h[:4], struct.unpack("<I", h[4:])[0]
                if tag == b"LIST" and n < 1 << 20:
                    d = f.read(n + (n & 1))
                    o = 4
                    while d[:4] == b"INFO" and o + 8 <= len(d):
                        k = struct.unpack_from("<I", d, o + 4)[0]
                        if d[o:o + 4] == b"ICOP":
                            return d[o + 8:o + 8 + k].split(b"\0")[0].decode("cp1252", "replace")
                        o += 8 + k + (k & 1)
                else:
                    f.seek(n + (n & 1), 1)
    except OSError:
        return ""
