# PANELESS Explorer - what a file says about itself (docprop.dll of Windows 2000): title, subject, author, category, keywords, comments, source.
# They are kept where the format has a place for them: Office files (old and new), OpenDocument, JPEG, PNG and MP3.  Everything else, and a field
# the format has no place for, goes into the file's extended attributes (freedesktop.org names), which copying and moving take along.
# A file is written beside the old one, read back, and only then put in its place: a power cut leaves the old or the new file.
import errno
import io
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile
import zlib

FIELDS = ('title', 'subject', 'author', 'category', 'keywords', 'comments', 'source')
ATTR = {'title': 'user.dublincore.title', 'subject': 'user.dublincore.subject', 'author': 'user.dublincore.creator', 'category': 'user.xdg.category',
        'keywords': 'user.xdg.tags', 'comments': 'user.xdg.comment', 'source': 'user.dublincore.source'}
OLE = ('.doc', '.dot', '.xls', '.xlt', '.ppt', '.pot', '.pps', '.msi', '.vsd', '.pub')
OOXML = ('.docx', '.dotx', '.docm', '.dotm', '.xlsx', '.xlsm', '.xltx', '.xltm', '.pptx', '.pptm', '.potx', '.ppsx')
ODF = ('.odt', '.ott', '.ods', '.ots', '.odp', '.otp', '.odg', '.odf')
BIG = 1 << 29                       # a file that has to be written anew: at most 512 MB


class NoPlace(Exception):
    """this file cannot take the values itself"""


# ---------------------------------------------------------------------------------------------- extended attributes
def attr_read(path):
    out = {}
    try:
        names = os.listxattr(path)
    except OSError:
        return out
    for k, a in ATTR.items():
        if a in names:
            try:
                out[k] = os.getxattr(path, a).decode('utf-8', 'replace').rstrip('\0')
            except OSError:
                pass
    return out


def attr_write(path, values):
    """{field: text, or None to take it away}.  OSError when the disk has no such attributes"""
    for k, v in values.items():
        if v is None:
            try:
                os.removexattr(path, ATTR[k])
            except OSError:
                pass
        else:
            os.setxattr(path, ATTR[k], v.encode('utf-8'))


def attr_possible(path):
    """Has the file's disk room for them?  Asking for one that is not there tells it without writing"""
    try:
        os.getxattr(path, ATTR['title'])
        return True
    except OSError as e:
        return e.errno == errno.ENODATA


# ---------------------------------------------------------------------------------------------- Office 97 files (compound files)
FREE, END, FATSECT = 0xffffffff, 0xfffffffe, 0xfffffffd
SUMMARY, DOCSUMMARY = '\x05SummaryInformation', '\x05DocumentSummaryInformation'


class Compound:
    def __init__(self, data):
        self.d = bytearray(data)
        if data[:8] != b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1' or len(data) < 1024:
            raise NoPlace
        self.size = 1 << struct.unpack_from('<H', data, 30)[0]
        if self.size not in (512, 4096):
            raise NoPlace
        self.dir1, self.cutoff, self.mini1 = struct.unpack_from('<I4xII', data, 48)
        difat = list(struct.unpack_from('<109I', data, 76))
        n, seen = struct.unpack_from('<I', data, 68)[0], set()
        while n < FATSECT - 1 and n not in seen:
            seen.add(n)
            v = struct.unpack('<%dI' % (self.size // 4), self.sector(n))
            difat += v[:-1]
            n = v[-1]
        self.fats = [x for x in difat if x < FATSECT - 1]
        self.fat = []
        for x in self.fats:
            self.fat += struct.unpack('<%dI' % (self.size // 4), self.sector(x))
        self.dirs = self.chain(self.dir1)
        self.entries = {}
        for i, s in enumerate(self.dirs):
            for j in range(0, self.size, 128):
                at = self.at(s) + j
                ln = struct.unpack_from('<H', self.d, at + 64)[0]
                if self.d[at + 66] in (2, 5) and 2 <= ln <= 64:
                    name = bytes(self.d[at:at + ln - 2]).decode('utf-16le', 'replace')
                    self.entries.setdefault(name if self.d[at + 66] == 2 else '/', at)
        if '/' not in self.entries:
            raise NoPlace

    def at(self, n):
        return (n + 1) * self.size

    def sector(self, n):
        a = self.at(n)
        if a + self.size > len(self.d) + self.size - 1:
            raise NoPlace
        return bytes(self.d[a:a + self.size]).ljust(self.size, b'\0')

    def chain(self, n):
        out, seen = [], set()
        while n < FATSECT - 1:
            if n in seen or n >= len(self.fat):
                raise NoPlace
            seen.add(n)
            out.append(n)
            n = self.fat[n]
        return out

    def where(self, name):
        at = self.entries.get(name)
        return (at,) + struct.unpack_from('<II', self.d, at + 116) if at is not None else (None, END, 0)

    def minifat(self):
        secs = self.chain(self.mini1)
        return secs, [x for s in secs for x in struct.unpack('<%dI' % (self.size // 4), self.sector(s))]

    def read(self, name):
        at, start, size = self.where(name)
        if at is None:
            return None
        if size >= self.cutoff:
            return b''.join(self.sector(s) for s in self.chain(start))[:size]
        box = b''.join(self.sector(s) for s in self.chain(self.where('/')[1]))
        mf, out, n = self.minifat()[1], b'', start
        while n < FATSECT - 1 and len(out) < size:
            if n >= len(mf):
                raise NoPlace
            out += box[n * 64:n * 64 + 64]
            n = mf[n]
        return out[:size]

    def set_fat(self, n, v):
        self.fat[n] = v
        per = self.size // 4
        struct.pack_into('<I', self.d, self.at(self.fats[n // per]) + n % per * 4, v)

    def free(self, start):
        for i in range(start, len(self.fat)):
            if self.fat[i] == FREE:
                return i
        new = len(self.fat)                                         # the table is full: one more sector of it
        slot = next((i for i in range(109) if struct.unpack_from('<I', self.d, 76 + 4 * i)[0] == FREE), None)
        if slot is None:
            raise NoPlace
        self.reach(new)
        self.d[self.at(new):self.at(new + 1)] = b'\xff' * self.size
        struct.pack_into('<I', self.d, 76 + 4 * slot, new)
        struct.pack_into('<I', self.d, 44, struct.unpack_from('<I', self.d, 44)[0] + 1)
        self.fats.append(new)
        self.fat += [FREE] * (self.size // 4)
        self.set_fat(new, FATSECT)
        return new + 1

    def reach(self, n):
        self.d += b'\0' * max(0, self.at(n + 1) - len(self.d))

    def write(self, name, data):
        """The stream gets sectors of its own (streams from 4096 bytes on have them)"""
        at, start, size = self.where(name)
        if at is None:
            raise NoPlace
        data = data.ljust(self.cutoff, b'\0')
        have = self.chain(start) if size >= self.cutoff else []
        if size and size < self.cutoff:
            secs, mf = self.minifat()
            n, per = start, self.size // 4
            while n < FATSECT - 1:
                if n >= len(mf):
                    raise NoPlace
                i, n = n, mf[n]
                mf[i] = FREE
                struct.pack_into('<I', self.d, self.at(secs[i // per]) + i % per * 4, FREE)
        need = -(-len(data) // self.size)
        while len(have) < need:
            n = self.free(max(have) if have else 0)
            self.reach(n)
            self.set_fat(n, END)
            have.append(n)
        for s in have[need:]:
            self.set_fat(s, FREE)
        have = have[:need]
        for i, s in enumerate(have):
            self.set_fat(s, have[i + 1] if i + 1 < need else END)
            self.reach(s)
            self.d[self.at(s):self.at(s + 1)] = data[i * self.size:(i + 1) * self.size].ljust(self.size, b'\0')
        struct.pack_into('<II', self.d, at + 116, have[0], len(data))


def props_read(raw):
    """[(id, whole raw value)] of the first section, the code page"""
    if not raw or len(raw) < 48 or raw[:2] != b'\xfe\xff':
        raise NoPlace
    base = struct.unpack_from('<I', raw, 44)[0]
    size, count = struct.unpack_from('<II', raw, base)
    if count > 4096 or base + size > len(raw) + 3:
        raise NoPlace
    where = [struct.unpack_from('<II', raw, base + 8 + 8 * i) for i in range(count)]
    ends = sorted({o for _i, o in where} | {size})
    out = [(i, raw[base + o:base + ends[ends.index(o) + 1]]) for i, o in where if o < size]
    cp = next((struct.unpack_from('<H', v, 4)[0] for i, v in out if i == 1 and len(v) >= 6), 1252)
    return out, cp


def codec(cp):
    return {65001: 'utf-8', 1200: 'utf-16le', 10000: 'mac_roman'}.get(cp, 'cp%d' % cp)


def prop_text(v, cp):
    kind, n = struct.unpack_from('<II', v)
    if kind == 30:
        return v[8:8 + n].decode(codec(cp), 'replace').split('\0')[0]
    if kind == 31:
        return v[8:8 + 2 * n].decode('utf-16le', 'replace').split('\0')[0]
    return None


def prop_value(v, cp):
    kind = struct.unpack_from('<I', v)[0]
    if kind == 2:
        return struct.unpack_from('<h', v, 4)[0]
    if kind == 3:
        return struct.unpack_from('<i', v, 4)[0]
    if kind == 64:
        return struct.unpack_from('<Q', v, 4)[0]
    return prop_text(v, cp)


def props_write(raw, new):
    """The stream with new texts {id: text}; all other values stay byte for byte"""
    have, cp = props_read(raw)
    try:
        enc = codec(cp)
        for t in new.values():
            t.encode(enc)
    except (UnicodeEncodeError, LookupError):                        # letters the code page has not: UTF-8 for all texts of this section
        texts = {i: prop_text(v, cp) for i, v in have if struct.unpack_from('<I', v)[0] == 30}
        if any(struct.unpack_from('<I', v)[0] > 0x1000 for _i, v in have):          # lists with texts inside cannot follow
            raise NoPlace from None
        new, enc = {**texts, **new}, 'utf-8'
        have = [(i, struct.pack('<IHH', 2, 65001, 0) if i == 1 else v) for i, v in have]
        if not any(i == 1 for i, _v in have):
            have.insert(0, (1, struct.pack('<IHH', 2, 65001, 0)))

    def packed(t):
        b = t.encode(enc) + (b'\0\0' if enc == 'utf-16le' else b'\0')
        return struct.pack('<II', 30, len(b)) + b + b'\0' * (-len(b) % 4)
    rows = [(i, packed(new[i]) if i in new else v) for i, v in have if new.get(i) != '']
    rows += [(i, packed(t)) for i, t in new.items() if t and i not in dict(have)]
    at, index, body = 8 + 8 * len(rows), b'', b''
    for i, v in rows:
        v += b'\0' * (-len(v) % 4)
        index += struct.pack('<II', i, at + len(body))
        body += v
    sec = struct.pack('<II', at + len(body), len(rows)) + index + body
    n = struct.unpack_from('<I', raw, 24)[0]
    if n == 1:
        return raw[:44] + struct.pack('<I', 48) + sec
    b2 = struct.unpack_from('<I', raw, 64)[0]                          # the user's own fields in the second section stay as they are
    s2 = raw[b2:b2 + struct.unpack_from('<I', raw, b2)[0]]
    return raw[:44] + struct.pack('<I', 68) + raw[48:64] + struct.pack('<I', 68 + len(sec)) + sec + s2


OLE1 = {'title': 2, 'subject': 3, 'author': 4, 'keywords': 5, 'comments': 6}
MORE1 = {7: 'Template', 8: 'LastAuthor', 9: 'RevNumber', 10: 'EditTime', 11: 'LastPrinted', 12: 'CreateDTM', 13: 'LastSaveDTM', 14: 'PageCount', 15: 'WordCount',
         16: 'CharCount', 18: 'AppName'}
MORE2 = {3: 'PresFormat', 5: 'LineCount', 6: 'ParCount', 7: 'SlideCount', 8: 'NoteCount', 9: 'HiddenCount', 14: 'Manager', 15: 'Company'}


def ole_read(data):
    c = Compound(data)
    out, more = {}, {}
    raw = c.read(SUMMARY)
    if raw:
        have, cp = props_read(raw)
        for i, v in have:
            for k, n in OLE1.items():
                if n == i:
                    out[k] = prop_text(v, cp) or ''
            if i in MORE1:
                more[MORE1[i]] = prop_value(v, cp)
    raw = c.read(DOCSUMMARY)
    if raw:
        try:
            have, cp = props_read(raw)
        except NoPlace:
            have = []
        for i, v in have:
            if i == 2:
                out['category'] = prop_text(v, cp) or ''
            elif i in MORE2:
                more[MORE2[i]] = prop_value(v, cp)
    return out, more


def ole_write(data, new):
    c = Compound(data)
    one = {OLE1[k]: v for k, v in new.items() if k in OLE1}
    done = set()
    if one:
        c.write(SUMMARY, props_write(c.read(SUMMARY), one))
        done |= {k for k in new if k in OLE1}
    if 'category' in new and c.where(DOCSUMMARY)[0] is not None:
        c.write(DOCSUMMARY, props_write(c.read(DOCSUMMARY), {2: new['category']}))
        done.add('category')
    return bytes(c.d), done


# ---------------------------------------------------------------------------------------------- Office 2007 files and OpenDocument (zip)
CP = 'http://schemas.openxmlformats.org/package/2006/metadata/core-properties'
DC = 'http://purl.org/dc/elements/1.1/'
OFFICE, META = 'urn:oasis:names:tc:opendocument:xmlns:office:1.0', 'urn:oasis:names:tc:opendocument:xmlns:meta:1.0'
CORE = {'title': (DC, 'title'), 'subject': (DC, 'subject'), 'author': (DC, 'creator'), 'keywords': (CP, 'keywords'), 'comments': (DC, 'description'),
        'category': (CP, 'category')}


def xml(data):
    if len(data) > 1 << 22 or b'<!DOCTYPE' in data or b'<!ENTITY' in data:
        raise NoPlace
    try:
        for _e, (prefix, uri) in ET.iterparse(io.BytesIO(data), ('start-ns',)):         # the prefixes stay as they were
            if not re.fullmatch(r'ns\d+', prefix):
                ET.register_namespace(prefix, uri)
        return ET.fromstring(data)
    except (ET.ParseError, ValueError):
        raise NoPlace from None


def dump(root):
    return b'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n' + ET.tostring(root, encoding='utf-8')


def put(parent, tag, value):
    e = parent.find('{%s}%s' % tag)
    if not value:
        if e is not None:
            parent.remove(e)
        return
    if e is None:
        e = ET.SubElement(parent, '{%s}%s' % tag)
    for x in list(e):
        e.remove(x)
    e.text = value


def zip_part(z, name):
    try:
        i = z.getinfo(name)
        return z.read(name) if i.file_size < 1 << 22 else None
    except (KeyError, RuntimeError, zipfile.BadZipFile, zlib.error, NotImplementedError):
        return None


def zip_replace(src, dst, name, data):
    """src with one part changed; all others are taken over as they are, packed"""
    with zipfile.ZipFile(src) as z, open(dst, 'w+b') as out:
        infos = sorted(z.infolist(), key=lambda i: i.header_offset)
        if len({i.filename for i in infos}) != len(infos):
            raise NoPlace
        ends = [i.header_offset for i in infos[1:]] + [z.start_dir]
        zo = zipfile.ZipFile(out, 'w')
        for i, end in zip(infos, ends):
            if i.filename == name:
                continue
            z.fp.seek(i.header_offset)
            i.header_offset = out.tell()
            left = end - z.fp.tell()
            while left > 0:
                b = z.fp.read(min(left, 1 << 20))
                if not b:
                    raise NoPlace
                out.write(b)
                left -= len(b)
            zo.filelist.append(i)
            zo.NameToInfo[i.filename] = i
        zo.start_dir = out.tell()
        zo._didModify = True
        n = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
        n.compress_type = zipfile.ZIP_DEFLATED
        zo.writestr(n, data)
        zo.comment = z.comment
        zo.close()
    with zipfile.ZipFile(src) as a, zipfile.ZipFile(dst) as b:
        was, now = ({i.filename: i.CRC for i in z.infolist() if i.filename != name} for z in (a, b))
        if was != now or b.testzip() is not None:
            raise NoPlace


def zip_read(path):
    ext = os.path.splitext(path)[1].lower()
    out, more = {}, {}
    with zipfile.ZipFile(path) as z:
        if ext in OOXML:
            c = zip_part(z, 'docProps/core.xml')
            if c:
                r = xml(c)
                out = {k: (r.findtext('{%s}%s' % t) or '') for k, t in CORE.items()}
                for tag, key in (((CP, 'lastModifiedBy'), 'LastAuthor'), ((CP, 'revision'), 'RevNumber'), ((CP, 'lastPrinted'), 'LastPrinted'),
                                 (('http://purl.org/dc/terms/', 'created'), 'CreateDTM'), (('http://purl.org/dc/terms/', 'modified'), 'LastSaveDTM')):
                    more[key] = r.findtext('{%s}%s' % tag)
            a = zip_part(z, 'docProps/app.xml')
            if a:
                got = {e.tag.rsplit('}', 1)[-1]: e.text for e in xml(a)}
                for t, key in (('Template', 'Template'), ('Application', 'AppName'), ('Pages', 'PageCount'), ('Words', 'WordCount'), ('Characters', 'CharCount'),
                               ('Lines', 'LineCount'), ('Paragraphs', 'ParCount'), ('Slides', 'SlideCount'), ('Notes', 'NoteCount'), ('Company', 'Company'),
                               ('Manager', 'Manager')):
                    more[key] = got.get(t)
        else:
            m = zip_part(z, 'meta.xml')
            r = xml(m).find('{%s}meta' % OFFICE) if m else None
            if r is not None:
                f = lambda ns, t: r.findtext('{%s}%s' % (ns, t)) or ''
                out = {'title': f(DC, 'title'), 'subject': f(DC, 'subject'), 'author': f(META, 'initial-creator') or f(DC, 'creator'), 'comments': f(DC, 'description'),
                       'keywords': '; '.join(e.text for e in r.findall('{%s}keyword' % META) if e.text)}
                more = {'LastAuthor': f(DC, 'creator'), 'RevNumber': f(META, 'editing-cycles'), 'AppName': f(META, 'generator').split('/')[0],
                        'CreateDTM': f(META, 'creation-date'), 'LastSaveDTM': f(DC, 'date'), 'LastPrinted': f(META, 'print-date')}
                s = r.find('{%s}document-statistic' % META)
                if s is not None:
                    for t, key in (('page-count', 'PageCount'), ('word-count', 'WordCount'), ('character-count', 'CharCount'), ('paragraph-count', 'ParCount')):
                        more[key] = s.get('{%s}%s' % (META, t))
    return out, more


def zip_write(path, new, dst):
    ext = os.path.splitext(path)[1].lower()
    with zipfile.ZipFile(path) as z:
        if any(n.startswith('_xmlsignatures/') or n == 'META-INF/documentsignatures.xml' for n in z.namelist()):
            raise NoPlace                                              # a signature would no longer be good
        name = 'docProps/core.xml' if ext in OOXML else 'meta.xml'
        part = zip_part(z, name)
    if not part:
        raise NoPlace
    r = xml(part)
    if ext in OOXML:
        for k, v in new.items():
            if k in CORE:
                put(r, CORE[k], v)
        done = {k for k in new if k in CORE}
    else:
        m = r.find('{%s}meta' % OFFICE)
        if m is None:
            raise NoPlace
        done = set()
        for k, v in new.items():
            if k in ('title', 'subject', 'comments'):
                put(m, (DC, 'description' if k == 'comments' else k), v)
            elif k == 'author':
                put(m, (META, 'initial-creator'), v)
                if not v:
                    put(m, (DC, 'creator'), '')
            elif k == 'keywords':
                for e in m.findall('{%s}keyword' % META):
                    m.remove(e)
                for w in re.split(r'\s*[;,]\s*', v):
                    if w:
                        ET.SubElement(m, '{%s}keyword' % META).text = w
            else:
                continue
            done.add(k)
    zip_replace(path, dst, name, dump(r))
    return done


# ---------------------------------------------------------------------------------------------- JPEG (XMP; Exif is only read), PNG (its text chunks)
XMP = b'http://ns.adobe.com/xap/1.0/\0'
RDF, PS = 'http://www.w3.org/1999/02/22-rdf-syntax-ns#', 'http://ns.adobe.com/photoshop/1.0/'
JPEG_XMP = {'title': (DC, 'title', 'Alt'), 'author': (DC, 'creator', 'Seq'), 'comments': (DC, 'description', 'Alt'), 'keywords': (DC, 'subject', 'Bag'),
            'subject': (PS, 'Headline', None)}
EXIF = {270: 'title', 315: 'author', 0x9c9b: 'title', 0x9c9c: 'comments', 0x9c9d: 'author', 0x9c9e: 'keywords', 0x9c9f: 'subject'}


def jpeg_parts(d):
    """(position, length) of the segments before the picture itself"""
    if d[:2] != b'\xff\xd8':
        raise NoPlace
    p, out = 2, []
    while p + 4 <= len(d) and d[p] == 0xff and d[p + 1] not in (0xda, 0xd9):
        n = struct.unpack_from('>H', d, p + 2)[0] + 2
        out.append((p, n))
        p += n
    if p + 2 > len(d) or d[p] != 0xff:
        raise NoPlace
    return out


def jpeg_packet(d):
    for p, n in jpeg_parts(d):
        if d[p + 1] == 0xe1 and d[p + 4:p + 4 + len(XMP)] == XMP:
            return p, n, d[p + 4 + len(XMP):p + n]
    return None


def jpeg_read(d):
    out = {}
    try:
        from PIL import Image
        ex = Image.open(io.BytesIO(d)).getexif()
        for tag, k in EXIF.items():
            v = ex.get(tag)
            if isinstance(v, bytes):
                v = v.decode('utf-16le', 'replace')
            if isinstance(v, tuple):
                v = bytes(v).decode('utf-16le', 'replace')
            if v and str(v).strip('\0 '):
                out[k] = str(v).split('\0')[0].strip()
    except Exception:                                                  # a damaged Exif block: then only the rest
        pass
    x = jpeg_packet(d)
    if x:
        r = xml(x[2].strip(b' \r\n\t\0'))
        for k, (ns, tag, box) in JPEG_XMP.items():
            for desc in r.iter('{%s}Description' % RDF):
                e = desc.find('{%s}%s' % (ns, tag))
                v = desc.get('{%s}%s' % (ns, tag)) if e is None else '; '.join(i.text for i in e.iter('{%s}li' % RDF) if i.text) if box else e.text
                if v:
                    out[k] = v
    return out


def jpeg_write(d, new):
    x = jpeg_packet(d)
    ET.register_namespace('rdf', RDF)
    ET.register_namespace('dc', DC)
    ET.register_namespace('photoshop', PS)
    ET.register_namespace('x', 'adobe:ns:meta/')
    if x:
        r = xml(x[2].strip(b' \r\n\t\0'))
        rdf = r if r.tag == '{%s}RDF' % RDF else r.find('.//{%s}RDF' % RDF)
        if rdf is None:
            raise NoPlace
    else:
        r = ET.Element('{adobe:ns:meta/}xmpmeta')
        rdf = ET.SubElement(r, '{%s}RDF' % RDF)
    descs = rdf.findall('{%s}Description' % RDF) or [ET.SubElement(rdf, '{%s}Description' % RDF, {'{%s}about' % RDF: ''})]
    done = set()
    seen = jpeg_read(d)
    for k, v in new.items():
        if k not in JPEG_XMP or not v and seen.get(k) and not (x and jpeg_only_xmp(d, k)):
            continue                                                   # the text is in the camera's Exif block, which is not changed
        ns, tag, box = JPEG_XMP[k]
        for q in descs:
            q.attrib.pop('{%s}%s' % (ns, tag), None)
            for e in q.findall('{%s}%s' % (ns, tag)):
                q.remove(e)
        if v:
            e = ET.SubElement(descs[0], '{%s}%s' % (ns, tag))
            if box:
                b = ET.SubElement(e, '{%s}%s' % (RDF, box))
                for w in (re.split(r'\s*[;,]\s*', v) if box == 'Bag' else [v]):
                    if w:
                        ET.SubElement(b, '{%s}li' % RDF, {'{http://www.w3.org/XML/1998/namespace}lang': 'x-default'} if box == 'Alt' else {}).text = w
            else:
                e.text = v
        done.add(k)
    body = XMP + b'<?xpacket begin="\xef\xbb\xbf" id="W5M0MpCehiHzreSzNTczkc9d"?>' + ET.tostring(r, encoding='utf-8') + b'<?xpacket end="w"?>'
    if len(body) > 65533:
        raise NoPlace
    seg = b'\xff\xe1' + struct.pack('>H', len(body) + 2) + body
    if x:
        return d[:x[0]] + seg + d[x[0] + x[1]:], done
    at = 2
    for p, n in jpeg_parts(d):                                         # after JFIF and Exif
        if d[p + 1] == 0xe0 or d[p + 1] == 0xe1 and d[p + 4:p + 8] == b'Exif':
            at = p + n
        else:
            break
    return d[:at] + seg + d[at:], done


def jpeg_only_xmp(d, k):
    """is the text of k in XMP alone?"""
    try:
        from PIL import Image
        ex = Image.open(io.BytesIO(d)).getexif()
        return not any(ex.get(t) for t, n in EXIF.items() if n == k)
    except Exception:
        return False


PNG = {'title': 'Title', 'subject': 'Subject', 'author': 'Author', 'comments': 'Description', 'keywords': 'Keywords', 'category': 'Category', 'source': 'Source'}


def png_chunks(d):
    if d[:8] != b'\x89PNG\r\n\x1a\n':
        raise NoPlace
    p, out = 8, []
    while p + 12 <= len(d):
        n, kind = struct.unpack_from('>I4s', d, p)
        if p + 12 + n > len(d):
            raise NoPlace
        out.append((kind, d[p + 8:p + 8 + n], d[p:p + 12 + n]))
        p += 12 + n
        if kind == b'IEND':
            return out, d[p:]
    raise NoPlace


def png_text(kind, b):
    key, _, rest = b.partition(b'\0')
    key = key.decode('latin-1')
    try:
        if kind == b'tEXt':
            return key, rest.decode('latin-1')
        if kind == b'zTXt':
            return key, zlib.decompressobj().decompress(rest[1:], 1 << 20).decode('latin-1')
        packed, rest = rest[0], rest[2:].split(b'\0', 2)[2]
        return key, (zlib.decompressobj().decompress(rest, 1 << 20) if packed else rest).decode('utf-8', 'replace')
    except (IndexError, zlib.error):
        return key, ''


def png_read(d):
    out = {}
    for kind, b, _w in png_chunks(d)[0]:
        if kind in (b'tEXt', b'zTXt', b'iTXt'):
            key, v = png_text(kind, b)
            for k, n in PNG.items():
                if key.lower() == n.lower() or k == 'comments' and key.lower() == 'comment' and k not in out:
                    out[k] = v
    return out


def png_write(d, new):
    chunks, tail = png_chunks(d)
    gone = {PNG[k].lower() for k in new if k in PNG} | ({'comment'} if 'comments' in new else set())
    keep = [c for c in chunks if c[0] not in (b'tEXt', b'zTXt', b'iTXt') or png_text(c[0], c[1])[0].lower() not in gone]
    out, put_in = [d[:8]], False
    for kind, _b, whole in keep:
        out.append(whole)
        if not put_in:                                                 # behind IHDR
            put_in = True
            for k, v in new.items():
                if k in PNG and v:
                    try:
                        c = b'tEXt' + PNG[k].encode() + b'\0' + v.encode('latin-1')
                    except UnicodeEncodeError:
                        c = b'iTXt' + PNG[k].encode() + b'\0\0\0\0\0' + v.encode('utf-8')
                    out.append(struct.pack('>I', len(c) - 4) + c + struct.pack('>I', zlib.crc32(c)))
    return b''.join(out) + tail, {k for k in new if k in PNG}


# ---------------------------------------------------------------------------------------------- MP3 (ID3 version 2.3 and 2.4)
ID3 = {'title': b'TIT2', 'subject': b'TIT3', 'author': b'TPE1', 'comments': b'COMM'}


def syncsafe(b):
    return b[0] << 21 | b[1] << 14 | b[2] << 7 | b[3]


def id3_frames(d):
    """version, [(name, flags, body)], where the music begins"""
    if d[:3] != b'ID3':
        return 3, [], 0
    ver, flags, size = d[3], d[5], syncsafe(d[6:10])
    if ver not in (3, 4) or flags or 10 + size > len(d):               # compressed or otherwise special ones stay as they are
        raise NoPlace
    p, out = 10, []
    while p + 10 <= 10 + size and d[p]:
        name = d[p:p + 4]
        n = syncsafe(d[p + 4:p + 8]) if ver == 4 else struct.unpack_from('>I', d, p + 4)[0]
        if not re.fullmatch(rb'[A-Z0-9]{4}', name) or p + 10 + n > 10 + size:
            raise NoPlace
        out.append((name, d[p + 8:p + 10], d[p + 10:p + 10 + n]))
        p += 10 + n
    return ver, out, 10 + size


def id3_text(b):
    enc = ('latin-1', 'utf-16', 'utf-16-be', 'utf-8')[b[0]] if b and b[0] < 4 else 'latin-1'
    return b[1:].decode(enc, 'replace')


def id3_comment(b):
    """(description, text) of a COMM frame"""
    t = id3_text(b[:1] + b[4:])
    a, _, v = t.partition('\0')
    return a, v.lstrip('\ufeff\ufffe').strip('\0')


def mp3_read(d, tail=b''):
    out = {}
    try:
        _v, frames, _s = id3_frames(d)
    except NoPlace:
        frames = []
    for name, fl, b in frames:
        if fl[1:] != b'\0':
            continue
        for k, n in ID3.items():
            if n == name and k not in out:
                if name == b'COMM':
                    a, v = id3_comment(b)
                    if a:
                        continue
                    out[k] = v
                else:
                    out[k] = '; '.join(x for x in id3_text(b).replace('\ufeff', '').split('\0') if x)
    if tail[:3] == b'TAG':
        for k, a, n in (('title', 3, 30), ('author', 33, 30), ('comments', 97, 28)):
            v = tail[a:a + n].split(b'\0')[0].decode('latin-1').strip()
            if v and k not in out:
                out[k] = v
    return out


def mp3_write(d, new):
    if d[:3] != b'ID3' and not (d[:1] == b'\xff' and len(d) > 2 and d[1] & 0xe0 == 0xe0):
        raise NoPlace
    ver, frames, start = id3_frames(d)
    tail = d[-128:] if d[-128:-125] == b'TAG' else b''
    have = mp3_read(d)
    done = {k for k in new if k in ID3 and (new[k] or k in have or not mp3_read(b'', tail).get(k))}
    gone = {ID3[k] for k in done}
    keep = [f for f in frames if f[0] not in gone or f[0] == b'COMM' and id3_comment(f[2])[0]]
    for k in done:
        v = new[k]
        if v:
            enc, code = (0, 'latin-1')
            try:
                v.encode('latin-1')
            except UnicodeEncodeError:
                enc, code = 1, 'utf-16'
            if k == 'comments':
                body = bytes((enc,)) + b'eng' + ('\0'.encode(code) if enc == 0 else b'\xff\xfe\0\0') + v.encode(code)
            else:
                body = bytes((enc,)) + v.encode(code)
            keep.insert(0, (ID3[k], b'\0\0', body))
    out = b''
    for name, fl, b in keep:
        n = len(b)
        out += name + (bytes((n >> 21 & 127, n >> 14 & 127, n >> 7 & 127, n & 127)) if ver == 4 else struct.pack('>I', n)) + fl + b
    out += b'\0' * 256
    n = len(out)
    return b'ID3' + bytes((ver, 0, 0, n >> 21 & 127, n >> 14 & 127, n >> 7 & 127, n & 127)) + out + d[start:], done


# ---------------------------------------------------------------------------------------------- reading and writing a file
def kind_of(path):
    e = os.path.splitext(path)[1].lower()
    return ('ole' if e in OLE else 'zip' if e in OOXML + ODF else 'jpeg' if e in ('.jpg', '.jpeg', '.jpe', '.jfif') else 'png' if e == '.png'
            else 'mp3' if e == '.mp3' else None)


def inside(path):
    """what the format itself holds: ({field: text}, {docprop2's name: value})"""
    k = kind_of(path)
    try:
        if k is None or os.path.getsize(path) > BIG:
            return {}, {}
        if k == 'zip':
            return zip_read(path)
        with open(path, 'rb') as f:
            if k == 'mp3':                                             # the music itself is not needed
                d = f.read(10)
                d += f.read(min(syncsafe(d[6:10]), 1 << 24)) if d[:3] == b'ID3' and len(d) == 10 else b''
                f.seek(max(0, os.path.getsize(path) - 128))
                return mp3_read(d, f.read()), {}
            d = f.read()
        return ole_read(d) if k == 'ole' else ({'jpeg': jpeg_read, 'png': png_read}[k](d), {})
    except (NoPlace, OSError, struct.error, IndexError, ValueError, zipfile.BadZipFile, KeyError, MemoryError):
        return {}, {}


def read(path):
    """({field: text}, further values)"""
    out, more = inside(path)
    out = {k: v for k, v in out.items() if v}
    out.update(attr_read(path))
    return {k: v for k, v in out.items() if v}, {k: v for k, v in more.items() if v not in (None, '', 0)}


def possible(path):
    """Is there a place for the values of this file?"""
    return kind_of(path) in ('ole', 'zip', 'png', 'jpeg', 'mp3') and bool(inside(path)[0]) or attr_possible(path)


def replace(path, tmp):
    """tmp takes the place of path, with its rights, owner and attributes"""
    st = os.stat(path)
    if st.st_nlink == 1 and st.st_uid == os.geteuid():
        shutil.copystat(path, tmp)
        try:
            os.chown(tmp, -1, st.st_gid)
        except OSError:
            pass
        os.utime(tmp)
        with open(tmp, 'rb') as f:
            os.fsync(f.fileno())
        os.replace(tmp, path)
        d = os.open(os.path.dirname(path) or '.', os.O_RDONLY)
        try:
            os.fsync(d)
        finally:
            os.close(d)
        return
    with open(tmp, 'rb') as a, open(path, 'r+b') as b:                  # other names of the file, or another owner: they must stay
        try:
            os.posix_fallocate(b.fileno(), 0, max(1, os.path.getsize(tmp)))     # the room first: a full disk must not cut the file off half way
        except OSError as e:
            b.truncate(st.st_size)
            if e.errno in (errno.ENOSPC, errno.EDQUOT, errno.EFBIG):
                raise
        shutil.copyfileobj(a, b, 1 << 20)
        b.truncate()
        os.fsync(b.fileno())


def beside(path, folder):
    """Where the new file is written.  An encrypted file in a plain folder: in the user's own encrypted work folder, or the new one could be read by all"""
    free = os.access(folder, os.W_OK)
    if '/usr/lib/paneless' not in sys.path:
        sys.path.append('/usr/lib/paneless')
    import efs
    if efs.encrypted(path) and not (free and efs.encrypted(folder)):
        return efs.anchor(efs.current())
    return folder if free else None


def write(path, new):
    """Store {field: text}.  OSError when it could not be done; the file is as before then"""
    new = {k: re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '', v or '') for k, v in new.items() if k in FIELDS}
    path = os.path.realpath(path)
    if not os.access(path, os.W_OK):
        raise PermissionError(13, 'Access is denied.', path)
    done, k = set(), kind_of(path)
    if k and os.path.exists(os.path.join(os.path.dirname(path), '.~lock.%s#' % os.path.basename(path))):       # open in an Office program
        raise OSError(errno.EBUSY, 'The file is in use by another application.', path)
    if k and os.path.getsize(path) <= BIG:
        folder = os.path.dirname(path)
        fd, tmp = tempfile.mkstemp('', '.~sum', beside(path, folder))
        os.close(fd)
        try:
            if k == 'zip':
                done = zip_write(path, new, tmp)
            else:
                with open(path, 'rb') as f:
                    d = f.read()
                out, done = {'ole': ole_write, 'jpeg': jpeg_write, 'png': png_write, 'mp3': mp3_write}[k](d, new)
                with open(tmp, 'wb') as f:
                    f.write(out)
            if done:
                check = os.path.join(os.path.dirname(tmp), os.path.basename(tmp) + os.path.splitext(path)[1])
                os.rename(tmp, check)
                tmp = check
                back = inside(tmp)[0]
                same = lambda a, b: re.split(r'\s*[;,]\s*', a or '') == re.split(r'\s*[;,]\s*', b or '')
                if not all(same(back.get(f, ''), new[f]) for f in done):
                    raise NoPlace
                replace(path, tmp)
        except (NoPlace, struct.error, IndexError, KeyError, ValueError, zipfile.BadZipFile, RuntimeError, MemoryError):
            done = set()
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)
    mine = inside(path)[0] if k else {}
    # the rest beside the file's content; '' covers a text the content has and that cannot be taken out
    attr_write(path, {f: None if f in done or not v and not mine.get(f) else v for f, v in new.items()})


# ---------------------------------------------------------------------------------------------- pictures, sound and video: what they are
def picture(path):
    """[(docprop2's string, value)]"""
    from PIL import Image
    im = Image.open(path)
    dpi = im.info.get('dpi') or (0, 0)
    bits = {'1': 1, 'L': 8, 'P': 8, 'LA': 16, 'RGB': 24, 'YCbCr': 24, 'RGBA': 32, 'CMYK': 32, 'I;16': 16, 'I': 32, 'F': 32}.get(im.mode)
    colour = {'1': 13011, 'L': 13012, 'LA': 13013, 'P': 13014, 'RGB': 13015, 'RGBA': 13017, 'CMYK': 13019, 'YCbCr': 13020, 'LAB': 13021}.get(im.mode)
    kind = {'GIF': 13002, 'BMP': 13003, 'DIB': 13003, 'JPEG': 13004, 'TIFF': 13005, 'PNG': 13006, 'PCD': 13007, 'PCX': 13008, 'TGA': 13009}.get(im.format)
    return [(6001, kind or im.format), (6003, '%d pixels' % im.width), (6004, '%d pixels' % im.height),
            (6005, '%d DPI' % round(dpi[0]) if dpi[0] else None), (6006, '%d DPI' % round(dpi[1]) if dpi[1] else None),
            (6007, str(bits) if bits else None), (6009, colour)]


def media(path):
    """ffprobe's answer: {'audio': stream, 'video': stream, 'tags': {...}}"""
    import json
    try:
        r = subprocess.run(['ffprobe', '-v', 'quiet', '-protocol_whitelist', 'file', '-of', 'json', '-show_format', '-show_streams', 'file:' + path],
                           capture_output=True, timeout=8, stdin=subprocess.DEVNULL)
        j = json.loads(r.stdout or b'{}')
    except (OSError, ValueError, subprocess.SubprocessError):
        return {}
    out = {'format': j.get('format', {})}
    for s in j.get('streams', []):
        if s.get('codec_type') in ('audio', 'video') and not s.get('disposition', {}).get('attached_pic'):
            out.setdefault(s['codec_type'], s)
    return out


# ---------------------------------------------------------------------------------------------- version information of a program or library
def version(path):
    """{'fixed': '5.0.2195.1', 'texts': {name: text}, 'language': number} or None"""
    with open(path, 'rb') as f:
        head = f.read(4096)
        if head[:2] != b'MZ':
            return None
        pe = struct.unpack_from('<I', head, 60)[0]
        f.seek(pe)
        h = f.read(4096)
        if h[:4] != b'PE\0\0':
            return None
        nsec, opt = struct.unpack_from('<H', h, 6)[0], struct.unpack_from('<H', h, 20)[0]
        wide = struct.unpack_from('<H', h, 24)[0] == 0x20b
        rva, size = struct.unpack_from('<II', h, 24 + (112 if wide else 96) + 16)
        secs = [struct.unpack_from('<IIII', h, 24 + opt + 40 * i + 8) for i in range(min(nsec, 96)) if 24 + opt + 40 * i + 40 <= len(h)]

        def at(r):
            for vs, va, rs, ro in secs:
                if va <= r < va + max(vs, rs):
                    return r - va + ro
            raise ValueError
        if not rva:
            return None
        f.seek(at(rva))
        res = f.read(min(size, 1 << 24))

        def first(off, want=None):
            a, b = struct.unpack_from('<HH', res, off + 12)
            for i in range(a + b):
                n, o = struct.unpack_from('<II', res, off + 16 + 8 * i)
                if want is None or n == want:
                    return n, o
            return None, None
        lang, _n = 0, None
        _n, o = first(0, 16)                                           # RT_VERSION
        for _level in range(2):
            if o is None or not o & 0x80000000:
                return None
            lang, o = first(o & 0x7fffffff)
        if o is None or o & 0x80000000:
            return None
        r, n = struct.unpack_from('<II', res, o)
        f.seek(at(r))
        v = f.read(min(n, 1 << 20))
    out = {'fixed': '', 'texts': {}, 'language': lang & 0xffff}

    def walk(p, end, depth):
        while p + 6 <= end:
            ln, vl, text = struct.unpack_from('<HHH', v, p)
            if ln < 6:
                return
            stop = min(p + ln, end)
            q = p + 6
            while q + 2 <= stop and v[q:q + 2] != b'\0\0':
                q += 2
            key = v[p + 6:q].decode('utf-16le', 'replace')
            q = q + 2 + 3 & ~3
            if key == 'VS_VERSION_INFO' and vl >= 52:
                a, b = struct.unpack_from('<II', v, q + 8)
                out['fixed'] = '%d.%d.%d.%d' % (a >> 16, a & 65535, b >> 16, b & 65535)
            if depth == 3:
                out['texts'].setdefault(key, v[q:stop].decode('utf-16le', 'replace').split('\0')[0].strip())
            elif key != 'VarFileInfo' and depth < 3:
                walk(q + (vl if depth == 0 else 0) + 3 & ~3, stop, depth + 1)
            elif key == 'VarFileInfo':
                i = v.find('Translation\0'.encode('utf-16le'), q, stop)
                if i > 0:
                    out['language'] = struct.unpack_from('<H', v, i + 24 + 3 & ~3)[0]
            p = p + ln + 3 & ~3
    walk(0, len(v), 0)
    return out
