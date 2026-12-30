#!/usr/bin/python3
"""The sounds of PowerPoint 2000's lists (Slide Transition, Custom Animation, Action Settings) that LibreOffice's gallery does not have, made by calculation:
no recording of anybody is in them.  usage: make-pptsounds.py     (writes office/rootfs/usr/share/paneless/media/office/*.wav, the same bytes every time)"""
import math
import os
import random
import wave

R = 22050
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "rootfs/usr/share/paneless/media/office")
rng = random.Random(2000)


class Wave(list):
    """a row of samples that one can add and multiply"""
    def _with(self, o, f):
        return Wave(map(f, self, o)) if isinstance(o, list) else Wave(f(x, o) for x in self)

    def __add__(self, o):
        return self._with(o, lambda a, b: a + b)

    def __mul__(self, o):
        return self._with(o, lambda a, b: a * b)

    def __truediv__(self, o):
        return self._with(o, lambda a, b: a / b)
    __radd__, __rmul__, __iadd__ = __add__, __mul__, __add__


def make(s, f):
    """s seconds of f(time)"""
    return Wave(f(i / R) for i in range(int(s * R)))


noise = lambda s: make(s, lambda _t: rng.uniform(-1, 1))
sine = lambda f, s, p=0: make(s, lambda t: math.sin(2 * math.pi * f * t + p))
square = lambda f, s, p=0: make(s, lambda t: 1 if math.sin(2 * math.pi * f * t + p) >= 0 else -1)


def one(x, f, high):
    """a filter of the second order at f (Butterworth)"""
    w = 2 * math.pi * min(f, R * .45) / R
    c, al = math.cos(w), math.sin(w) / math.sqrt(2)
    b1 = -(1 + c) if high else 1 - c
    b0 = abs(b1) / 2
    a0, a1, a2 = 1 + al, -2 * c, 1 - al
    b0, b1, a1, a2 = b0 / a0, b1 / a0, a1 / a0, a2 / a0
    out, x1, x2, y1, y2 = Wave(), 0, 0, 0, 0
    for v in x:
        y = b0 * v + b1 * x1 + b0 * x2 - a1 * y1 - a2 * y2
        x2, x1, y2, y1 = x1, v, y1, y
        out.append(y)
    return out


band = lambda x, lo, hi: one(one(x, lo, True), hi, False)
fall = lambda x, k: Wave(v * math.exp(-k * i / R) for i, v in enumerate(x))


def mix(s, *parts):
    out = [0.0] * int(s * R)
    for at, x in parts:
        i = int(at * R)
        for j, v in enumerate(x[:len(out) - i]):
            out[i + j] += v
    return Wave(out)


def total(waves):
    out = None
    for w in waves:
        out = w if out is None else out + w
    return out


def glide(freqs, phase=0):
    out, p = Wave(), phase
    for f in freqs:
        p += 2 * math.pi * f / R
        out.append(math.sin(p))
    return out


click = lambda f=3000, k=150: fall(band(noise(.05), f / 2, f * 1.5), k)


def camera():
    return mix(.42, (0, 1.2 * click(2500, 160)), (.035, .7 * click(1200, 90)), (.13, .5 * fall(band(noise(.2), 900, 4000), 22) * (.8 * square(55, .2) + 1)), (.31, click(2000, 120)))


def bell(f, s, k, parts=((1, 1), (2.76, .5), (5.4, .25), (8.9, .12))):
    return total(a * fall(sine(f * m, s), k * (1 + .5 * i)) for i, (m, a) in enumerate(parts))


def cashregister():
    return mix(1.1, (0, click(1500, 80)), (.06, .8 * click(2400, 90)), (.12, .7 * bell(2100, .9, 5)), (.13, .3 * bell(2120, .9, 5)), (.3, .5 * fall(band(noise(.3), 300, 2500), 9)), (.52, .9 * click(500, 40)))


def chime():
    return mix(1.6, (0, bell(1046, 1.6, 3)), (.22, .8 * bell(1318, 1.3, 3)), (.44, .8 * bell(1568, 1.1, 3)))


def clapping():
    parts = []
    for i in range(90):
        a = rng.uniform(.25, 1)
        parts.append((rng.uniform(0, 1.75), a * fall(band(noise(.05), rng.uniform(500, 900), rng.uniform(1800, 4200)), rng.uniform(70, 130))))
    x = mix(1.9, *parts)
    return x * make(1.9, lambda t: min(1, t / .08, (1.9 - t) / .5))


def driveby():
    s = 1.9
    d = make(s, lambda t: math.sqrt(((t - .85) * 26) ** 2 + 9))             # a car passes three metres away
    v = make(s, lambda t: 26 * 26 * (t - .85) / math.sqrt(((t - .85) * 26) ** 2 + 9))
    f = Wave(95 * 340 / (340 + x * 1.8) for x in v)
    e = total(a * glide(f * m, m) for m, a in ((1, 1), (2, .8), (3, .5), (4.02, .4), (6, .2)))
    return (e * .5 + band(noise(s), 200, 1800) * 1.6) * Wave(x ** -1.3 for x in d) * make(s, lambda t: min(1, t / .1))


def drumroll():
    parts, at = [], 0
    while at < 1.7:
        parts.append((at, (.35 + .5 * at / 1.7 + rng.uniform(0, .15)) * (fall(band(noise(.09), 700, 6000), 45) + .5 * fall(sine(185, .09), 40))))
        at += rng.uniform(.034, .044)
    parts.append((1.76, 1.8 * (fall(band(noise(.4), 400, 7000), 14) + .8 * fall(sine(150, .4), 16))))
    return mix(2.2, *parts)


def gunshot():
    x = mix(1.0, (0, 2.5 * fall(noise(.12), 45)), (.004, 1.6 * fall(band(noise(.9), 60, 1200), 7)), (0, 1.2 * fall(glide(make(.3, lambda t: 140 - 95 * t / .3)), 12)), (.16, .35 * fall(band(noise(.7), 100, 900), 6)))
    return Wave(math.tanh(1.6 * v) for v in x)


def ricochet():
    f = make(.85, lambda t: 2900 * math.exp(-1.5 * t) * (1 + .03 * math.sin(2 * math.pi * 38 * t)))
    return mix(1.0, (0, 1.6 * fall(noise(.08), 60)), (.05, .9 * fall(glide(f), 3.5)), (.05, .3 * fall(glide(f * 1.51), 5)))


def brakes():
    s = 1.35
    f = make(s, lambda t: 1250 - 260 * t) + one(noise(s), 25, False) * 400
    x = total(a * glide(f * m, m) for m, a in ((1, 1), (2.01, .55), (3.02, .4), (1.27, .5)))
    return (x * (one(noise(s), 60, False) * 6 + 1) + .7 * band(noise(s), 700, 4000)) * make(s, lambda t: min(1, t / .04, (s - t) / .12))


def projector():
    return mix(.75, (0, .9 * click(900, 60)), (.05, .45 * band(noise(.38), 250, 1500) * (.6 * square(24, .38) + 1)), (.42, 1.5 * click(700, 45)), (.47, .8 * click(1600, 90)))


def typewriter():
    return mix(.16, (0, 1.2 * click(2800, 120)), (.012, .9 * fall(band(noise(.1), 250, 1200), 50)), (.07, .35 * click(1900, 130)))


def whoosh():
    s, x, out = .75, noise(.75), []
    for i in range(12):                                         # the band wanders up and down again
        c = 400 + 200 * i
        out.append(band(x, c * .7, c * 1.4) * make(s, lambda t: math.exp(-((t - (.12 + .28 * i / 11)) / .09) ** 2) + .7 * math.exp(-((t - (.68 - .26 * i / 11)) / .1) ** 2)))
    return total(out) * make(s, lambda t: math.sin(math.pi * min(1, t / s)) ** 1.2)


def main():
    os.makedirs(OUT, exist_ok=True)
    for f in (camera, cashregister, chime, clapping, driveby, drumroll, gunshot, ricochet, brakes, projector, typewriter, whoosh):
        rng.seed(f.__name__)                                    # the same bytes whatever is made before it
        x = f()
        x = x * (.82 / max(map(abs, x)))
        data = bytearray()
        for i, v in enumerate(x):
            data += int(v * min(1, (len(x) - i) / 110) * 32767).to_bytes(2, "little", signed=True)
        with wave.open(os.path.join(OUT, f.__name__ + ".wav"), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(R)
            w.writeframes(bytes(data))


main()
