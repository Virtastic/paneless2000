#!/usr/bin/env python3
"""A PPTP server for tests only (one client at a time): control connection, GRE and a pppd on a pty. usage: pptpsrv.py pppd-option...
Ubuntu has no pptpd any more; connection windows need a real tunnel with MS CHAP V2 and MPPE to show real values."""
import os, pty, select, socket, struct, subprocess, sys, tty
MAGIC = 0x1A2B3C4D
def msg(kind, body): return struct.pack('>HHIHH', 12 + len(body), 1, MAGIC, kind, 0) + body
def serve(c, peer):
    gre = socket.socket(socket.AF_INET, socket.SOCK_RAW, 47); gre.connect((peer, 0))
    buf, master, p, his, seq = b'', None, None, 0, 0
    try:
        while True:
            r = select.select([c, gre] + ([master] if master is not None else []), [], [])[0]
            if c in r:
                d = c.recv(4096)
                if not d: return
                buf += d
                while len(buf) >= 12 and len(buf) >= struct.unpack('>H', buf[:2])[0]:
                    n = struct.unpack('>H', buf[:2])[0]; m, buf = buf[:n], buf[n:]
                    kind = struct.unpack('>H', m[8:10])[0]
                    if kind == 1: c.sendall(msg(2, struct.pack('>HBBIIHH64s64s', 0x100, 1, 0, 3, 3, 1, 1, b'test', b'test')))
                    elif kind == 5: c.sendall(msg(6, m[12:16] + b'\1\0\0\0'))
                    elif kind == 7:
                        his = struct.unpack('>H', m[12:14])[0]
                        c.sendall(msg(8, struct.pack('>HHBBHIHHI', 77, his, 1, 0, 0, 100000000, 64, 0, 0)))
                        master, slave = pty.openpty(); tty.setraw(master); tty.setraw(slave)
                        p = subprocess.Popen(['pppd', os.ttyname(slave), 'sync', 'nodetach', 'local', 'noccp' if '--noccp' in sys.argv else 'lcp-echo-interval', *([] if '--noccp' in sys.argv else ['0']),
                                              *[a for a in sys.argv[1:] if a != '--noccp']])
                    elif kind in (3, 12): return
            if gre in r:
                d = gre.recv(65535); d = d[(d[0] & 15) * 4:]
                flags, proto, size, _call = struct.unpack('>HHHH', d[:8])
                if proto == 0x880b and flags & 0x1000 and master is not None:
                    at = 12 + (4 if flags & 0x80 else 0); f = d[at:at + size]
                    os.write(master, f if f[:2] == b'\xff\x03' else b'\xff\x03' + f)
            if master is not None and master in r:
                f = os.read(master, 65535)
                gre.send(struct.pack('>HHHHI', 0x3001, 0x880b, len(f), his, seq) + f); seq += 1
    except OSError as e: print('ended:', e, flush=True)
    finally:
        if p: p.terminate(); p.wait()
        if master is not None: os.close(master); os.close(slave)
        gre.close(); c.close()
s = socket.create_server(('', 1723))
while True:
    c, a = s.accept(); print('call from', a[0], flush=True); serve(c, a[0])
