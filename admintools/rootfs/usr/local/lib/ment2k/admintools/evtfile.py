"""Windows event log files (.evt): the format Event Viewer saves and opens.

write(path, records) and read(path); a record is a dict with number, time (seconds), type (TYPES), event, category, source,
computer, strings [text], data (bytes), sid (bytes, a multiple of 4 long).  What we write opens in the Event Viewer of a real Windows too: it says that it
does not know the description of the event and shows our text.  Reading checks every length: the file may be damaged.
"""
import struct

MAGIC = 0x654c664c                          # "LfLe"
TYPES = {1: 'Error', 2: 'Warning', 4: 'Information', 8: 'Success Audit', 16: 'Failure Audit', 0: 'Information'}
OWN = 0x2000                                # reserved flags of a record: its one string is the whole description
NUMBERS = {'Error': 1, 'Warning': 2, 'Information': 4, 'Success Audit': 8, 'Failure Audit': 16}
MAXFILE = 256 << 20


def _z(s):
    return s.replace('\0', ' ').encode('utf-16-le', 'replace') + b'\0\0'


def write(f, records):
    """records: oldest first"""
    head = 48
    f.write(b'\0' * head)
    pos = head
    for i, r in enumerate(records, 1):
        names = _z(r['source']) + _z(r['computer'])
        names += b'\0' * (-(56 + len(names)) % 4)
        sid = r.get('sid', b'')
        at = 56 + len(names)
        names += sid
        text = b''.join(_z(s[:15000]) for s in r['strings'])        # a string of a record has at most 32 KB
        data = r.get('data', b'')
        n = 56 + len(names) + len(text) + len(data)
        pad = -n % 4
        size = n + pad + 4
        rec = struct.pack('<IIIIIIHHHHIIIIII', size, MAGIC, i, int(r['time']) & 0xffffffff, int(r['time']) & 0xffffffff, r['event'] & 0xffffffff,
                          NUMBERS.get(r['type'], 4), len(r['strings']), r['category'] & 0xffff, OWN, 0, at + len(sid), len(sid), at, len(data), at + len(sid) + len(text))
        f.write(rec + names + text + data + b'\0' * pad + struct.pack('<I', size))
        pos += size
    n = len(records)
    f.write(struct.pack('<IIIIIIIIII', 40, 0x11111111, 0x22222222, 0x33333333, 0x44444444, head, pos, n + 1, 1 if n else 0, 40))
    f.seek(0)
    f.write(struct.pack('<IIIIIIIIIIII', 48, MAGIC, 1, 1, head, pos, n + 1, 1 if n else 0, max(65536, (pos + 40 + 65535) // 65536 * 65536), 0, 0, 48))


def _text(b, o):
    e = o
    while e + 2 <= len(b) and b[e:e + 2] != b'\0\0':
        e += 2
    return b[o:e].decode('utf-16-le', 'replace'), e + 2


def read(path):
    """The records, oldest first; ValueError when it is not an event log"""
    with open(path, 'rb') as f:
        b = f.read(MAXFILE)
    if len(b) < 48 or struct.unpack_from('<II', b) != (48, MAGIC):
        raise ValueError('The event log file is corrupt.')
    start, end = struct.unpack_from('<II', b, 16)
    out = []
    pos = start if 48 <= start < len(b) else 48
    turned = False
    seen = set()
    while len(out) < 1000000:
        if pos + 8 > len(b):                                       # a full log goes on at the beginning of the file
            if turned:
                break
            pos, turned = 48, True
            continue
        size, magic = struct.unpack_from('<II', b, pos)
        if size == 40 and magic == 0x11111111 or pos in seen:
            break
        if magic != MAGIC or size < 56 or size & 3 or size > 1 << 20:
            if turned or pos + 4 > len(b):
                break
            if len(b) - pos < 56:
                pos, turned = 48, True
                continue
            break
        seen.add(pos)
        rec = b[pos:pos + size]
        if len(rec) < size and not turned:                          # the record goes on at the beginning of the file
            rest = size - len(rec)
            rec += b[48:48 + rest]
            pos, turned = 48 + rest, True
        else:
            pos += size
        if len(rec) < size:
            break
        (_s, _m, num, when, _w, event, kind, nstr, cat, flags, _c, stroff, sidlen, sidoff, dlen, doff) = struct.unpack_from('<IIIIIIHHHHIIIIII', rec)
        src, o = _text(rec, 56)
        comp, _o = _text(rec, o)
        strings, o = [], stroff
        for _ in range(min(nstr, 200)):
            if o >= len(rec):
                break
            t, o = _text(rec, o)
            strings.append(t)
        out.append({'number': num, 'time': when, 'type': TYPES.get(kind, 'Information'), 'event': event & 0xffff, 'category': cat, 'source': src,
                    'computer': comp, 'own': flags == OWN, 'strings': strings, 'data': rec[doff:doff + dlen] if doff + dlen <= len(rec) else b'',
                    'sid': rec[sidoff:sidoff + sidlen] if sidlen and sidoff + sidlen <= len(rec) else b''})
    return out
