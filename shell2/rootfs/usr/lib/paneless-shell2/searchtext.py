# PANELESS shell2 - "Containing text": is a text in a file?  (searchengine.py; no GTK in here)
#
# The bytes of every file are read to the end, as UTF-8, UTF-16 and Windows-1252.  In a compressed Office document, a PDF file or
# a Rich Text file the words are not there as they stand: those are taken out first.
import html
import re
import subprocess
import zipfile

CHUNK = 1024 * 1024
PART = 64 * 1024 * 1024                  # of one part of a document, unpacked: a small file must not fill the memory
OFFICE = re.compile(r'\.(?:doc|dot|xls|xlt|ppt|pot|pps)[xm]|\.(?:od[tspgf]|ot[tspg]|sx[wcid])$', re.I)
PARTS = re.compile(r'(?:word/(?:document|header\d*|footer\d*|footnotes|endnotes|comments)|xl/(?:sharedStrings|comments\d*|workbook)|xl/worksheets/[^/]+|'
                   r'ppt/(?:slides|notesSlides|comments)/[^/]+|docProps/(?:core|app)|content|meta|styles)\.xml$')
OLE = b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1'
BREAK = re.compile(r'</(?:w:p|a:p|text:p|text:h|si|is|c|v|dc:\w+|cp:\w+|meta:[\w-]+|sheet)>|<(?:w:tab|w:br|w:cr|text:s|text:tab|text:line-break|a:br|sheet)\b[^>]*>')
RTF = re.compile(r"\\'([0-9a-fA-F]{2})|\\u(-?\d+) ?(?:\\'[0-9a-fA-F]{2}|\?)?|\\(par|line|tab|cell|row)\b ?|\\[a-z]+-?\d* ?|\\([{}\\~_-])|[{}\r\n]")


class Finder:
    def __init__(self, text, case, cancelled):
        self.text, self.case, self.cancelled = text, case, cancelled
        self.plain = self.fold(' '.join(text.split()) or text)
        self.needles = []
        for enc in ('utf-8', 'utf-16-le', 'cp1252'):
            try:
                b = text.encode(enc)
            except UnicodeError:
                continue
            if case or text.isascii():                         # by far the quickest way
                n = b if case else b.lower()
                if n not in self.needles:
                    self.needles.append(n)
            else:                                              # each letter large or small
                one = [{c.encode(enc, 'ignore') for c in {ch, ch.lower(), ch.upper()} if len(c) == 1} for ch in text]
                self.needles.append(re.compile(b''.join(b'(?:' + b'|'.join(re.escape(c) for c in sorted(o) if c) + b')' for o in one), re.S))
        self.keep = 4 * len(text) + 8

    def fold(self, s):
        return s if self.case else s.lower()

    # ---- the bytes as they are
    def in_bytes(self, data):
        low = None
        for n in self.needles:
            if not isinstance(n, bytes):
                if n.search(data):
                    return True
                continue
            if low is None:
                low = data if self.case else data.lower()
            if n in low:
                return True
        return False

    def raw(self, f):
        tail = b''
        while not self.cancelled():
            buf = f.read(CHUNK)
            if not buf:
                return False
            data = tail + buf
            if self.in_bytes(data):
                return True
            tail = data[-self.keep:]
        return False

    # ---- the words of a document
    def words(self, s):
        return self.plain in self.fold(' '.join(s.split()))

    def zipped(self, f):
        with zipfile.ZipFile(f) as z:
            for i in z.infolist():
                if self.cancelled():
                    return False
                if PARTS.match(i.filename):
                    with z.open(i) as part:
                        s = part.read(PART).decode('utf-8', 'replace')
                    names = ' '.join(re.findall(r'<(?:sheet|table:table)\b[^>]*?name="([^"]*)"', s))      # of the sheets of a workbook
                    if self.words(html.unescape(re.sub(r'<[^>]*>', '', BREAK.sub(' ', s)) + ' ' + names)):
                        return True
        return False

    def ole(self, f):
        import olefile                                          # the text of a Word 97 file is spread over the sectors of the disk image
        with olefile.OleFileIO(f) as o:
            for name in o.listdir():
                if self.cancelled():
                    return False
                with o.openstream(name) as s:
                    if self.raw(s):
                        return True
        return False

    def pdf(self, path):
        p = subprocess.Popen(['pdftotext', '-q', '-enc', 'UTF-8', '--', path, '-'], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL)
        try:
            tail = b''
            while not self.cancelled():
                buf = p.stdout.read(CHUNK)
                if not buf:
                    return False
                data = tail + buf
                if self.words(data.decode('utf-8', 'ignore')):
                    return True
                tail = data[-self.keep:]
            return False
        finally:
            p.kill()
            p.stdout.close()
            p.wait()

    def rtf(self, f):
        def one(m):
            if m[1]:
                return bytes((int(m[1], 16),)).decode('cp1252', 'replace')
            if m[2]:
                return chr(int(m[2]) & 0xffff)
            return ' ' if m[3] else {'~': ' ', '_': '-'}.get(m[4], '' if m[4] == '-' else m[4]) if m[4] else ''
        return self.words(RTF.sub(one, f.read(PART).decode('latin-1')))

    def inside(self, path):
        with open(path, 'rb') as f:
            head = f.read(8)
            f.seek(0)
            try:
                if head[:4] == b'PK\3\4' and OFFICE.search(path):
                    return self.zipped(f)
                if head == OLE and self.ole(f) or head[:5] == b'{\\rtf' and self.rtf(f) or head[:5] == b'%PDF-' and self.pdf(path):
                    return True
            except Exception:                                   # a damaged or protected document: what can be read as it is
                pass
            f.seek(0)
            return self.raw(f)
