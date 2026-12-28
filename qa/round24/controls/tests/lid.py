#!/usr/bin/env python3
"""a laptop's lid for the test machine (uinput): lid.py & ; echo close|open > /run/lid"""
import fcntl, os, struct, time
UI = lambda n: 0x5500 | n
f = os.open('/dev/uinput', os.O_WRONLY)
fcntl.ioctl(f, 0x40045564, 5)              # UI_SET_EVBIT EV_SW
fcntl.ioctl(f, 0x4004556d, 0)              # UI_SET_SWBIT SW_LID
fcntl.ioctl(f, 0x405c5503, struct.pack('HHHH80sI', 0x19, 0, 5, 0, b'Lid Switch', 0))   # UI_DEV_SETUP
fcntl.ioctl(f, UI(1))
try: os.mkfifo('/run/lid')
except FileExistsError: pass
while True:
    for w in open('/run/lid').read().split():
        v = 1 if w == 'close' else 0
        os.write(f, struct.pack('qqHHi', 0, 0, 5, 0, v) + struct.pack('qqHHi', 0, 0, 0, 0, 0))
