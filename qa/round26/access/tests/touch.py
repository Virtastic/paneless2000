#!/usr/bin/python3
"""touch.py X,Y [X,Y ...]: a touch screen made with uinput taps these places (pixels of the screen, W H from the first line of xrandr given as WH=2400x1600). Root, test machine only."""
import fcntl, os, struct, sys, time
W, H = map(int, os.environ.get("WH", "2400x1600").split("x"))
U = os.open("/dev/uinput", os.O_WRONLY | os.O_NONBLOCK)
io = lambda n, v=0: fcntl.ioctl(U, 0x40045500 | n, v)
for e in (0, 1, 3): io(100, e)                                   # UI_SET_EVBIT: SYN KEY ABS
io(101, 0x14a)                                                   # BTN_TOUCH
io(110, 1)                                                       # INPUT_PROP_DIRECT
for a, top in ((0, W - 1), (1, H - 1), (0x2f, 1), (0x35, W - 1), (0x36, H - 1), (0x39, 65535)):
    io(103, a)
    fcntl.ioctl(U, 0x401c5504, struct.pack("H2xiiiiii", a, 0, 0, top, 0, 0, 10 if a in (0, 1, 0x35, 0x36) else 0))
fcntl.ioctl(U, 0x405c5503, struct.pack("4H80sI", 3, 0x1234, 0x5678, 1, b"Test touch screen", 0))
fcntl.ioctl(U, 0x5501)
ev = lambda t, c, v: os.write(U, struct.pack("qqHHi", 0, 0, t, c, v))
time.sleep(3)
for n, p in enumerate(sys.argv[1:]):
    x, y = map(int, p.split(","))
    for t, c, v in ((3, 0x2f, 0), (3, 0x39, n + 1), (3, 0x35, x), (3, 0x36, y), (1, 0x14a, 1), (3, 0, x), (3, 1, y), (0, 0, 0)): ev(t, c, v)
    time.sleep(.12)
    for t, c, v in ((3, 0x39, -1), (1, 0x14a, 0), (0, 0, 0)): ev(t, c, v)
    time.sleep(.6)
time.sleep(1)
