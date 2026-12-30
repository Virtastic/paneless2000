"""Messages between computers as the Messenger service of Windows 2000 sends them (net send, Send Console Message).

The message protocol of the SMB "core": a NetBIOS session (port 139) to NAME<03>, then one block (0xD0) or start, text, end (0xD5, 0xD7, 0xD6); to a whole
workgroup a datagram to the mailslot \\MAILSLOT\\MESSNGR (port 138); names are asked for on port 137.  There is no password in it: whoever can reach the
port can send a text, which is why the service is off until it is started, takes messages from local networks only and shows the sender's address."""
import json
import os
import re
import socket
import struct
import unicodedata

SOCKET = '/run/paneless-messenger/socket'
CODE = 'cp850'
ONE, START, END, TEXT = 0xd0, 0xd5, 0xd6, 0xd7
SENT, NOT_FOUND, NOT_RECEIVED, NOT_STARTED = 0, 2273, 2282, 2284                # netmsg.dll's numbers
MOST = 1600
NAME = re.compile(r"[^\x00-\x20\"*+,/:;<=>?\[\]\\|\x7f-\xff][^\x00-\x1f\"*+,/:;<=>?\[\]\\|]{0,14}")


def computer():
    return socket.gethostname().split('.')[0].upper()[:15]


def clean(text, most=MOST, lines=True):
    """what came from another computer, fit to be shown"""
    text = text.replace('\r\n', '\n').replace('\r', '\n').replace('\x14', '\n').replace('\t', '    ')
    return ''.join(c for c in text[:most] if c == '\n' and lines or c == ' ' or c.isprintable() and unicodedata.category(c) not in ('Cf', 'Co', 'Cn')).strip()


# -------------------------------------------------------------------------------------------------------------------- NetBIOS names
def encoded(name, suffix=3, pad=b' '):
    raw = name.upper().encode(CODE, 'replace')[:15].ljust(15, pad) + bytes([suffix])
    return b'\x20' + b''.join(bytes((65 + (c >> 4), 65 + (c & 15))) for c in raw) + b'\0'


def decoded(b):
    """(name, suffix) of 34 bytes"""
    if len(b) < 34 or b[0] != 32 or b[33] or any(not 65 <= c <= 80 for c in b[1:33]):
        raise ValueError('name')
    raw = bytes((b[i] - 65 << 4) + b[i + 1] - 65 for i in range(1, 33, 2))
    return raw[:15].rstrip(b' \0').decode(CODE, 'replace').upper(), raw[15]


def broadcasts():
    """the broadcast addresses of the local networks"""
    out = []
    try:
        import subprocess
        for x in json.loads(subprocess.run(['ip', '-j', '-4', 'address', 'show', 'up'], capture_output=True, text=True, timeout=5).stdout or '[]'):
            out += [(a['broadcast'], a['local']) for a in x.get('addr_info', []) if a.get('broadcast')]
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        pass
    return out


def ask(name, suffix=3, wait=0.6):
    """the addresses of the computers that have this name"""
    q = struct.pack('>6H', os.getpid() & 0xffff, 0x0110, 1, 0, 0, 0) + encoded(name, suffix) + struct.pack('>2H', 0x20, 1)
    found = []
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        s.settimeout(wait)
        for _try in range(2):
            for b, _own in broadcasts():
                try:
                    s.sendto(q, (b, 137))
                except OSError:
                    continue
            try:
                while not found:
                    d, _peer = s.recvfrom(1024)
                    if d[:2] == q[:2] and len(d) >= 62 and d[2] & 0x80 and not d[3] & 15:
                        found.append(socket.inet_ntoa(d[58:62]))
            except OSError:
                pass
            if found:
                break
    return found


# -------------------------------------------------------------------------------------------------------------------- the blocks
def block(cmd, words=b'', data=b'', to=None, status=0):
    """a block, or the answer to the block `to`: with its numbers"""
    head = b'\0' * 18 + struct.pack('<H', os.getpid() & 0xffff) + b'\0' * 2 + b'\1\0' if to is None else b'\x80' + to[10:32]
    return b'\xffSMB' + bytes([cmd]) + struct.pack('<I', status) + head[-23:].rjust(23, b'\0') + bytes([len(words) // 2]) + words + struct.pack('<H', len(data)) + data


def frame(kind, data):
    return struct.pack('>I', kind << 24 | len(data)) + data


def read(s, most=9000):
    """(kind, contents) of one packet"""
    def full(n):
        b = b''
        while len(b) < n:
            c = s.recv(n - len(b))
            if not c:
                raise ConnectionError
            b += c
        return b
    while True:
        h = struct.unpack('>I', full(4))[0]
        n = h & 0x1ffff
        if n > most:
            raise ValueError('length')
        if h >> 24 != 0x85:                                                    # keep alive
            return h >> 24, full(n)


def parts(b):
    """(command, words, data) of a block"""
    if len(b) < 35 or b[:4] != b'\xffSMB' or len(b) < 35 + 2 * b[32]:
        raise ValueError('block')
    w = 33 + 2 * b[32]
    n = struct.unpack_from('<H', b, w)[0]
    if len(b) < w + 2 + n:
        raise ValueError('block')
    return b[4], b[33:w], b[w + 2:w + 2 + n]


def strings(data, n):
    """n texts, each with a 4 in front and a 0 behind -> (texts, what follows)"""
    out = []
    for _ in range(n):
        end = data.find(b'\0')
        if end < 0 or data[:1] != b'\4':
            raise ValueError('text')
        out.append(data[1:end].decode(CODE, 'replace'))
        data = data[end + 1:]
    return out, data


def body(data):
    """the text of a type 1 field"""
    if len(data) < 3 or data[0] != 1:
        raise ValueError('text')
    n = struct.unpack_from('<H', data, 1)[0]
    return data[3:3 + n]


# -------------------------------------------------------------------------------------------------------------------- sending
def deliver(address, to, text, sender):
    """to the messenger at this address -> one of netmsg.dll's numbers"""
    raw = text.replace('\n', '\r\n').encode(CODE, 'replace')[:MOST]
    try:
        with socket.create_connection((address, 139), 4) as s:
            s.settimeout(6)

            def told(cmd, words=b'', data=b''):
                s.sendall(frame(0, block(cmd, words, data)))
                kind, b = read(s)
                if kind or struct.unpack_from('<I', b, 5)[0]:
                    raise ValueError
                return parts(b)
            s.sendall(frame(0x81, encoded(to) + encoded(sender)))
            if read(s)[0] != 0x82:
                return NOT_FOUND
            who = b'\4' + sender.encode(CODE, 'replace') + b'\0\4' + to.encode(CODE, 'replace') + b'\0'
            if len(raw) <= 128:
                told(ONE, data=who + b'\1' + struct.pack('<H', len(raw)) + raw)
            else:
                group = told(START, data=who)[1][:2].ljust(2, b'\0')
                for i in range(0, len(raw), 128):
                    told(TEXT, group, b'\1' + struct.pack('<H', len(raw[i:i + 128])) + raw[i:i + 128])
                told(END, group)
            return SENT
    except (OSError, ValueError, struct.error, IndexError):
        return NOT_RECEIVED


def local(job):
    """a question to the service of this computer; None: it does not run"""
    try:
        with socket.socket(socket.AF_UNIX) as s:
            s.settimeout(5)
            s.connect(SOCKET)
            s.sendall(json.dumps(job).encode() + b'\n')
            return json.loads(s.makefile().readline())
    except (OSError, ValueError):
        return None


def send(name, text, sender):
    """net send NAME -> 0 or the number of the message"""
    name = name.strip().lstrip('\\')
    here = local({'do': 'names'})
    if name.upper() in [computer()] + (here or {}).get('all', []):
        return deliver('127.0.0.1', name.upper(), text, sender) if here else NOT_FOUND
    short = name if NAME.fullmatch(name) else None
    where = ask(short) if short else []
    to = name.upper()[:15]
    if not where:
        for n in (name, name + '.local') if '.' not in name else (name,):
            try:
                where = [socket.getaddrinfo(n, None, socket.AF_INET, socket.SOCK_STREAM)[0][4][0]]
                to = name.upper() if re.fullmatch(r'[\d.]+', name) else name.split('.')[0].upper()[:15]
                break
            except (OSError, UnicodeError):
                continue
    if not where:
        return NOT_FOUND
    r = deliver(where[0], to[:15], text, sender)
    return r


def send_all(group, text, sender):
    """net send *: a datagram to everybody in the workgroup -> True if it was cut"""
    raw = text.replace('\n', '\r\n').encode(CODE, 'replace')
    data = sender.encode(CODE, 'replace') + b'\0' + group.upper().encode(CODE, 'replace') + b'\0' + raw[:128] + b'\0'
    slot = b'\\MAILSLOT\\MESSNGR\0'
    at = 32 + 1 + 34 + 2 + len(slot)
    words = struct.pack('<HHHHBBHIHHHHHBB', 0, len(data), 0, 0, 0, 0, 0, 1000, 0, 0, 0, len(data), at, 3, 0) + struct.pack('<3H', 1, 0, 2)
    smb = block(0x25, words, slot + data)
    done = 0
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        for b, own in broadcasts():
            names = encoded(sender, 3) + encoded(group, 0)
            try:
                s.sendto(struct.pack('>BBH4sHHH', 0x11, 2, os.getpid() & 0xffff, socket.inet_aton(own), 138, len(names) + len(smb), 0) + names + smb, (b, 138))
                done += 1
            except OSError:
                continue
    return None if not done else len(raw) > 128


def mailslot(d):
    """(from, to, text) of such a datagram"""
    if len(d) < 82 or d[0] not in (0x10, 0x11, 0x12):
        raise ValueError
    cmd, words, _data = parts(d[82:])
    if cmd != 0x25 or len(words) < 28 or b'\\MAILSLOT\\MESSNGR\0' not in d[82:].upper():
        raise ValueError
    n, at = struct.unpack_from('<HH', words, 22)
    raw = d[82 + at:82 + at + n].split(b'\0')
    if len(raw) < 3:
        raise ValueError
    return tuple(x.decode(CODE, 'replace') for x in raw[:3])
