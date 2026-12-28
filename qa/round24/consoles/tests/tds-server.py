#!/usr/bin/python3 -I
"""A stand-in for a SQL Server on 127.0.0.1:1433 for the test machine: logon with sa/Test2000 only, and the four queries the ODBC wizard asks."""
import socket, struct, threading
U = lambda s: s.encode('utf-16-le')
def packet(t, d): return struct.pack('>BBHHBB', t, 1, len(d) + 8, 0, 1, 0) + d
def read(c):
    d, t = b'', 0
    while True:
        h = b''
        while len(h) < 8:
            x = c.recv(8 - len(h))
            if not x: return 0, b''
            h += x
        t, st, n = h[0], h[1], struct.unpack('>H', h[2:4])[0] - 8
        while n:
            x = c.recv(n); d += x; n -= len(x)
        if st & 1: return t, d
def info(tok, num, text, cls):
    b = struct.pack('<iBB', num, 1, cls) + struct.pack('<H', len(text)) + U(text) + b'\x04' + U('TEST') + b'\x00' + struct.pack('<i', 1)
    return bytes([tok]) + struct.pack('<H', len(b)) + b
def rows(names):
    d = b'\x81' + struct.pack('<H', 1) + struct.pack('<IH', 0, 8) + b'\xe7' + struct.pack('<H', 1024) + b'\x09\x04\xd0\x00\x34' + b'\x04' + U('name')
    for n in names: d += b'\xd1' + struct.pack('<H', len(U(n))) + U(n)
    return d + b'\xfd' + struct.pack('<HHQ', 0x10, 0xc1, len(names))
def serve(c):
    while True:
        t, d = read(c)
        if not t: return
        if t == 0x12:                                    # prelogin: version, encryption not supported
            o = b'\x00' + struct.pack('>HH', 11, 6) + b'\x01' + struct.pack('>HH', 17, 1) + b'\xff'
            c.sendall(packet(4, o + b'\x0a\x00\x10\x00\x00\x00' + b'\x02'))
        elif t == 0x10:                                  # login7
            at = lambda i: struct.unpack_from('<HH', d, 36 + 4 * i)
            user = d[at(1)[0]:at(1)[0] + 2 * at(1)[1]].decode('utf-16-le')
            pw = bytes((((b ^ 0xa5) << 4 | (b ^ 0xa5) >> 4) & 255) for b in d[at(2)[0]:at(2)[0] + 2 * at(2)[1]]).decode('utf-16-le')
            if (user, pw) != ('sa', 'Test2000'):
                c.sendall(packet(4, info(0xaa, 18456, "Login failed for user '%s'." % user, 14) + b'\xfd' + struct.pack('<HHQ', 2, 0, 0))); c.close(); return
            v = struct.unpack('<I', d[4:8])[0]
            b = b'\x01' + struct.pack('>I', v) + bytes([len('Microsoft SQL Server')]) + U('Microsoft SQL Server') + b'\x0a\x00\x10\x00'
            c.sendall(packet(4, b'\xad' + struct.pack('<H', len(b)) + b + b'\xfd' + struct.pack('<HHQ', 0, 0, 0)))
        elif t in (1, 3):
            q = d.decode('utf-16-le', 'ignore').lower()
            r = rows(['master', 'model', 'msdb', 'Northwind', 'pubs', 'tempdb']) if 'sysdatabases' in q else rows(['Deutsch', 'us_english']) if 'syslanguages' in q \
                else rows(['Microsoft SQL Server  2000 - 8.00.194']) if '@@version' in q else b'\xfd' + struct.pack('<HHQ', 0, 0, 0)
            c.sendall(packet(4, r))
        else: c.sendall(packet(4, b'\xfd' + struct.pack('<HHQ', 0x20, 0, 0)))
s = socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); s.bind(('127.0.0.1', 1433)); s.listen(5)
while True: threading.Thread(target=serve, args=(s.accept()[0],), daemon=True).start()
