#!/usr/bin/python3 -I
"""pad.py FIFO: a made-up worn joystick (uinput, root): says 0..255 on every axis, but rests at 100 and moves 20..200; lines on the FIFO:
"0 57" axis 0 to 57, "b" presses and releases the first button, "q" ends"""
import fcntl, os, struct, sys, time
U = os.open('/dev/uinput', os.O_WRONLY)
io = lambda n, v=0: fcntl.ioctl(U, n, v)
for ev in (1, 3): io(0x40045564, ev)                             # UI_SET_EVBIT
for b in (0x120, 0x121): io(0x40045565, b)
for a in (0, 1, 6): io(0x40045567, a)
io(0x405C5503, struct.pack('HHHH80sI', 3, 0x1234, 0x5678, 1, b'Test Joystick', 0))
for a in (0, 1, 6): io(0x401C5504, struct.pack('HHiiiiii', a, 0, 100, 0, 255, 0, 0, 0))
io(0x5501)
def ev(t, c, v): os.write(U, struct.pack('llHHi', 0, 0, t, c, v))
time.sleep(1)
for a, v in ((0, 101), (1, 101), (6, 21), (0, 100), (1, 100), (6, 20)): ev(3, a, v); ev(0, 0, 0)
os.path.exists(sys.argv[1]) or os.mkfifo(sys.argv[1])
while True:
    for l in open(sys.argv[1]):
        w = l.split()
        if w[0] == 'q': sys.exit()
        if w[0] == 'b':
            for v in (1, 0): ev(1, 0x120, v); ev(0, 0, 0); time.sleep(.1)
        else: ev(3, int(w[0]), int(w[1])); ev(0, 0, 0)
