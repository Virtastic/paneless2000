# PANELESS Explorer - what a document says about itself: Title, Author, Subject, Comment, Pages (columns, info tips)
# Office 97-2003 files (OLE summary information), Office Open XML and OpenDocument.  Reading never fails: {} means nothing known.
import os, re, struct, zipfile
import xml.etree.ElementTree as ET
import summary

KEYS = ('title', 'subject', 'author', 'comment', 'pages')
OLE = ('.doc', '.dot', '.xls', '.xlt', '.ppt', '.pot', '.msi', '.vsd', '.pub')
OOXML = ('.docx', '.dotx', '.docm', '.xlsx', '.xlsm', '.xltx', '.pptx', '.pptm', '.potx')
ODF = ('.odt', '.ott', '.ods', '.ots', '.odp', '.otp', '.odg', '.odf')
_cache = {}


def get(path):
    ext = os.path.splitext(path or '')[1].lower()
    read = _ole if ext in OLE else _ooxml if ext in OOXML else _odf if ext in ODF else None
    beside = {} if not path or '/gvfs/' in path else summary.attr_read(path)            # what the Summary page put beside the content
    if read is None and not beside:
        return {}
    try:
        st = os.stat(path)
    except OSError:
        return {}
    key = (path, st.st_mtime_ns, st.st_ctime_ns, st.st_size)
    if key not in _cache:
        if len(_cache) > 2000:
            _cache.clear()
        try:
            d = read(path) if read else {}
        except Exception:                    # damaged, encrypted or not what its name says
            d = {}
        d.update({'comment' if k == 'comments' else k: v for k, v in beside.items()})
        _cache[key] = {k: re.sub(r'\s+', ' ', str(v)).strip()[:260] for k, v in d.items() if v not in (None, '')}
    return _cache[key]


def _xml(z, name):
    if name not in z.namelist() or z.getinfo(name).file_size > 1 << 20:
        return {}
    data = z.read(name)
    if b'<!DOCTYPE' in data or b'<!ENTITY' in data:
        return {}
    out = {}
    for e in ET.fromstring(data).iter():
        tag = e.tag.rsplit('}', 1)[-1]
        if e.text and tag not in out:
            out[tag] = e.text
        for k, v in e.attrib.items():
            out.setdefault('@' + k.rsplit('}', 1)[-1], v)
    return out


def _ooxml(path):
    with zipfile.ZipFile(path) as z:
        c, a = _xml(z, 'docProps/core.xml'), _xml(z, 'docProps/app.xml')
    return {'title': c.get('title'), 'subject': c.get('subject'), 'author': c.get('creator'), 'comment': c.get('description'),
            'pages': a.get('Pages') or a.get('Slides')}


def _odf(path):
    with zipfile.ZipFile(path) as z:
        m = _xml(z, 'meta.xml')
    return {'title': m.get('title'), 'subject': m.get('subject'), 'author': m.get('initial-creator') or m.get('creator'),
            'comment': m.get('description'), 'pages': m.get('@page-count')}


def _ole(path):
    with open(path, 'rb') as f:
        head = f.read(512)
        if head[:8] != b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1':
            return {}
        size = 1 << struct.unpack_from('<H', head, 30)[0]
        nfat, first_dir, cutoff, first_mini = struct.unpack_from('<I', head, 44)[0], *struct.unpack_from('<I4xII', head, 48)

        def sector(n):
            f.seek((n + 1) * size)
            return f.read(size)
        fat = []
        for n in struct.unpack_from('<109I', head, 76)[:nfat]:
            if n < 0xfffffff0:
                fat += struct.unpack('<%dI' % (size // 4), sector(n).ljust(size, b'\xff'))

        def chain(n, limit=4096):
            out = []
            while n < len(fat) and len(out) < limit:
                out.append(sector(n))
                n = fat[n]
            return b''.join(out)
        d = chain(first_dir)
        root = entry = None
        for i in range(0, len(d) - 127, 128):
            ln = struct.unpack_from('<H', d, i + 64)[0]
            name = d[i:i + max(0, ln - 2)].decode('utf-16le', 'replace')
            start, length = struct.unpack_from('<II', d, i + 116)
            if d[i + 66] == 5:
                root = (start, length)
            elif name == '\x05SummaryInformation':
                entry = (start, length)
        if entry is None:
            return {}
        if entry[1] >= cutoff:
            s = chain(entry[0])[:entry[1]]
        else:
            mini, raw = chain(first_mini), chain(root[0], 65536)
            mfat = struct.unpack('<%dI' % (len(mini) // 4), mini)
            s, n = b'', entry[0]
            while n < len(mfat) and len(s) < entry[1]:
                s += raw[n * 64:n * 64 + 64]
                n = mfat[n]
    base = struct.unpack_from('<I', s, 44)[0]
    count = struct.unpack_from('<I', s, base + 4)[0]
    props, cp = {}, 'cp1252'
    for i in range(min(count, 64)):
        pid, off = struct.unpack_from('<II', s, base + 8 + 8 * i)
        kind = struct.unpack_from('<I', s, base + off)[0]
        if kind == 2:
            v = struct.unpack_from('<H', s, base + off + 4)[0]
        elif kind == 3:
            v = struct.unpack_from('<i', s, base + off + 4)[0]
        elif kind == 30:
            ln = struct.unpack_from('<I', s, base + off + 4)[0]
            v = s[base + off + 8:base + off + 8 + ln].split(b'\0')[0]
        else:
            continue
        props[pid] = v
    if props.get(1):
        cp = 'utf-8' if props[1] == 65001 else 'cp%d' % props[1]
    text = lambda b: b.decode(cp, 'replace') if isinstance(b, bytes) else None
    return {'title': text(props.get(2)), 'subject': text(props.get(3)), 'author': text(props.get(4)), 'comment': text(props.get(6)),
            'pages': props.get(14) or None}
