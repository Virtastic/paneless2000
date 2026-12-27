#!/usr/bin/env python3
"""modem.py SOCKET: a tiny AT modem for a test machine's second serial port (-chardev socket,server=off -device isa-serial)."""
import os
import socket
import sys

ANSWERS = {'+CGMI': 'Test Works', '+GMI': 'Test Works', '+CGMM': '56K Data Modem', '+GMM': '56K Data Modem', '+CGMR': '1.0', '+GMR': '1.0',
           '+CGSN': '490154203237518', '+GSN': '490154203237518', '+GCAP': '+GCAP: +CGSM,+DS,+ES', 'I': 'Test Works 56K Data Modem',
           '+CPIN?': '+CPIN: READY', '+CFUN?': '+CFUN: 1', '+CIMI': '001010123456789', '+CREG?': '+CREG: 0,1', '+CSQ': '+CSQ: 20,99',
           '+CGDCONT=?': '+CGDCONT: (1-3),"IP",,,(0),(0)', '+CGDCONT?': '', '+CLCK=?': '+CLCK: ("SC")', '+CMGF=?': '+CMGF: (0,1)'}
s = socket.socket(socket.AF_UNIX)
if os.path.exists(sys.argv[1]):
    os.unlink(sys.argv[1])
s.bind(sys.argv[1]); s.listen(1)
while True:
    c, _ = s.accept()
    line = b''
    while (b := c.recv(1)):
        if b not in b'\r\n':
            line += b
            continue
        cmd, line = line.decode('ascii', 'replace').strip().upper(), b''
        if cmd.startswith('AT'):
            body = cmd[2:]
            a = ANSWERS.get(body)
            known = a is not None or body[:1] in ('', 'E', 'V', 'Z', '&', 'X') or body.startswith(('+CMEE', '+CFUN=', '+CREG=', '+CSCS'))
            c.sendall(('\r\n%s\r\n' % a if a else '').encode() + (b'\r\nOK\r\n' if known else b'\r\nERROR\r\n'))
