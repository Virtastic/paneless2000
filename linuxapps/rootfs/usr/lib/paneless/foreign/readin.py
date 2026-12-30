"""The part of paneless-foreign that reads a stranger's file. It runs in a box without network, home folder or screen: /in is the file, /out the
only place it can write to.  readin.py msg|mdb|xcf  -> /out/x.eml, x.xlsx or x.png"""
import email.message
import email.policy
import email.utils
import html
import io
import itertools
import os
import re
import struct
import subprocess
import sys
import zipfile
import datetime

SRC, OUT = '/in', '/out/x.'
ROWS, CELL = 1048575, 32767                                          # what a sheet of Excel holds


# ------------------------------------------------------------------------------------ Outlook's message (.msg)
class Msg:
    def __init__(self, ole, at=()):
        self.ole, self.at = ole, list(at)
        self.names = {e[len(at)].upper(): e[len(at)] for e in ole.listdir(streams=True, storages=True) if e[:len(at)] == self.at and len(e) == len(at) + 1}

    def raw(self, tag):
        n = self.names.get('__SUBSTG1.0_' + tag)
        return self.ole.openstream(self.at + [n]).read() if n else None

    def text(self, prop):
        b = self.raw(prop + '001F')
        if b is not None:
            return b.decode('utf-16-le', 'replace').rstrip('\0')
        b = self.raw(prop + '001E')
        return b.decode(self.page(), 'replace').rstrip('\0') if b is not None else ''

    def fixed(self, prop):
        """a number or a time: they stand together in one stream"""
        n = self.names.get('__PROPERTIES_VERSION1.0')
        b = self.ole.openstream(self.at + [n]).read() if n else b''
        for head in (32, 24, 8):                                     # a message, one in another, a recipient or attachment
            for i in range(head, len(b) - 15, 16):
                tag, _flags, v = struct.unpack_from('<II8s', b, i)
                if tag >> 16 == int(prop, 16) and tag & 0xffff in (3, 0x40, 0xb):
                    return struct.unpack('<q', v)[0] if tag & 0xffff == 0x40 else struct.unpack('<i', v[:4])[0]
        return None

    def page(self):
        n = self.fixed('3FFD')
        try:
            ''.encode('cp%d' % n)
            return 'cp%d' % n
        except (LookupError, TypeError):
            return 'cp1252'

    def parts(self, what):
        return [Msg(self.ole, self.at + [n]) for k, n in sorted(self.names.items()) if k.startswith(what)]


def line(s):
    return re.sub(r'\s+', ' ', s).strip()


def mail(m):
    out = email.message.EmailMessage(policy=email.policy.SMTP.clone(utf8=False, max_line_length=900))
    head = email.message_from_string(m.text('007D') or '', policy=email.policy.compat32)
    who = m.text('5D01') or (m.text('0C1F') if '@' in m.text('0C1F') else '')
    out['Subject'] = line(m.text('0037'))
    put = email.utils.formataddr

    def address(name, mail_):
        name, mail_ = line(name).strip('\'"'), line(mail_)
        ascii_ = mail_ if re.fullmatch(r'[!-;=?-~]+@[!-;=?-~]+', mail_) else ''
        if ascii_:
            return put((name if name != ascii_ else '', ascii_))
        return '"%s"' % re.sub(r'["\\]', '', name) if name else ''       # an address of an Exchange server: only its name is known
    sender = address(m.text('0C1A') or m.text('0042'), who)
    if sender:
        out['From'] = sender
    lists = {1: [], 2: [], 3: []}
    for r in m.parts('__RECIP_VERSION1.0_'):
        a = address(r.text('3001'), r.text('39FE') or (r.text('3003') if '@' in r.text('3003') else ''))
        if a:
            lists.get(r.fixed('0C15'), lists[1]).append(a)
    for k, n in ((1, 'To'), (2, 'Cc'), (3, 'Bcc')):
        if lists[k]:
            out[n] = ', '.join(lists[k])
    for n in ('From', 'To', 'Cc'):                                   # what the servers wrote is more exact, where it is there
        if '@' in (head.get(n) or ''):
            del out[n]
            out[n] = line(head[n])
    when = m.fixed('0039') or m.fixed('0E06')
    if head.get('Date'):
        out['Date'] = line(head['Date'])
    elif when and when > 0:
        t = datetime.datetime(1601, 1, 1, tzinfo=datetime.timezone.utc) + datetime.timedelta(microseconds=when // 10)
        out['Date'] = email.utils.format_datetime(t)
    if re.fullmatch(r'<[^<>\s]{1,300}>', line(m.text('1035'))):
        out['Message-ID'] = line(m.text('1035'))
    page = m.text('1013')
    if not page and m.raw('10130102'):
        raw = m.raw('10130102')
        cp = m.fixed('3FDE')
        for c in ('utf-8' if cp == 65001 else 'cp%s' % cp, 'utf-8', 'cp1252'):
            try:
                page = raw.decode(c)
                break
            except (LookupError, UnicodeDecodeError):
                continue
    body = m.text('1000').replace('\r\n', '\n')
    out.set_content(body or (re.sub(r'<[^>]+>', '', page) if page else ''))
    if page:
        out.add_alternative(page, subtype='html')
    for a in m.parts('__ATTACH_VERSION1.0_'):
        name = line(a.text('3707') or a.text('3704') or a.text('3001')) or 'attachment'
        name = re.sub(r'[/\\\x00-\x1f]', '_', name)
        data = a.raw('37010102')
        if data is None:
            inner = a.names.get('__SUBSTG1.0_3701000D')
            if inner:
                try:
                    out.add_attachment(mail(Msg(a.ole, a.at + [inner])))
                except Exception:                                    # noqa: BLE001 - an object of another program
                    pass
            continue
        kind = a.text('370E')
        main, _s, sub = (kind if re.fullmatch(r'[\w.+-]+/[\w.+-]+', kind) and not kind.startswith(('message/', 'multipart/')) else 'application/octet-stream').partition('/')
        cid = line(a.text('3712')).strip('<>')
        out.add_attachment(data, maintype=main, subtype=sub, filename=name, **({'cid': '<%s>' % cid, 'disposition': 'inline'} if re.fullmatch(r'[!-;=?-~]+', cid) and page else {}))
    return out


def msg():
    import olefile
    with olefile.OleFileIO(SRC) as ole:
        m = Msg(ole)
        if not any(k.startswith('__SUBSTG1.0_') for k in m.names):
            raise ValueError('no message')
        with open(OUT + 'eml', 'wb') as f:
            f.write(mail(m).as_bytes())


# ------------------------------------------------------------------------------------ a database of Access (.mdb, .accdb) as an Excel workbook
def run(*a):
    r = subprocess.run(a, capture_output=True, timeout=100)
    if r.returncode:
        raise ValueError(r.stderr.decode('utf-8', 'replace')[:300])
    return r.stdout.decode('utf-8', 'replace')


def column(n):
    s = ''
    while True:
        s = chr(65 + n % 26) + s
        n = n // 26 - 1
        if n < 0:
            return s


def esc(s):
    return html.escape(re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]', '', s[:CELL]), quote=False)


def mdb():
    import csv
    names = [n for n in run('mdb-tables', '-1', SRC).split('\n') if n]
    if not names:
        raise ValueError('no tables')
    csv.field_size_limit(1 << 30)
    used, sheets = set(), []
    with zipfile.ZipFile(OUT + 'xlsx', 'w', zipfile.ZIP_DEFLATED) as z:
        for name in names[:250]:
            text = run('mdb-export', '-b', 'strip', '-D', '%Y-%m-%d', '-T', '%Y-%m-%d %H:%M:%S', SRC, name)
            title = base = re.sub(r"[\[\]:*?/\\']", '_', name)[:31] or 'Table'
            k = 1
            while title.lower() in used:
                k += 1
                title = base[:31 - len(str(k)) - 1] + '_' + str(k)
            used.add(title.lower())
            sheets.append(title)
            with z.open('xl/worksheets/sheet%d.xml' % len(sheets), 'w') as raw:
                w = io.TextIOWrapper(raw, 'utf-8')
                w.write('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                        '<sheetViews><sheetView workbookViewId="0"%s><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>'
                        % (' tabSelected="1"' if len(sheets) == 1 else ''))
                wide = []
                for row in itertools.islice(csv.reader(io.StringIO(text, newline='')), 300):
                    wide += [8] * (min(len(row), 16384) - len(wide))
                    wide = [max(a, min(60, len(v) + 2)) for a, v in itertools.zip_longest(wide, row[:16384], fillvalue='')]
                w.write('<cols>%s</cols>' % ''.join('<col min="%d" max="%d" width="%d" customWidth="1"/>' % (i, i, n) for i, n in enumerate(wide, 1)) if wide else '')
                w.write('<sheetData>')
                for r, row in enumerate(csv.reader(io.StringIO(text, newline='')), 1):
                    if r > ROWS:
                        break
                    w.write('<row r="%d">' % r)
                    for c, v in enumerate(row[:16384]):
                        if not v:
                            continue
                        if r > 1 and re.fullmatch(r'-?(0|[1-9]\d{0,14})(\.\d+)?([eE][+-]?\d+)?', v):
                            w.write('<c r="%s%d"><v>%s</v></c>' % (column(c), r, v))
                        else:
                            w.write('<c r="%s%d" t="inlineStr"%s><is><t xml:space="preserve">%s</t></is></c>' % (column(c), r, ' s="1"' if r == 1 else '', esc(v)))
                    w.write('</row>')
                w.write('</sheetData></worksheet>')
                w.flush()
                w.detach()
        n = range(1, len(sheets) + 1)
        main, rel = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main', 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
        ct = 'application/vnd.openxmlformats-officedocument.spreadsheetml.'
        top = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        z.writestr('[Content_Types].xml', top + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType='
                   '"application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" '
                   'ContentType="%ssheet.main+xml"/><Override PartName="/xl/styles.xml" ContentType="%sstyles+xml"/>' % (ct, ct) +
                   ''.join('<Override PartName="/xl/worksheets/sheet%d.xml" ContentType="%sworksheet+xml"/>' % (i, ct) for i in n) + '</Types>')
        z.writestr('_rels/.rels', top + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" '
                   'Type="%s/officeDocument" Target="xl/workbook.xml"/></Relationships>' % rel)
        z.writestr('xl/workbook.xml', top + '<workbook xmlns="%s" xmlns:r="%s"><sheets>' % (main, rel) +
                   ''.join('<sheet name="%s" sheetId="%d" r:id="rId%d"/>' % (html.escape(s), i, i) for i, s in zip(n, sheets)) + '</sheets></workbook>')
        z.writestr('xl/_rels/workbook.xml.rels', top + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' +
                   ''.join('<Relationship Id="rId%d" Type="%s/worksheet" Target="worksheets/sheet%d.xml"/>' % (i, rel, i) for i in n) +
                   '<Relationship Id="rId%d" Type="%s/styles" Target="styles.xml"/></Relationships>' % (len(sheets) + 1, rel))
        z.writestr('xl/styles.xml', top + '<styleSheet xmlns="%s"><fonts count="2"><font><sz val="10"/><name val="Arial"/></font><font><b/><sz val="10"/><name val="Arial"/></font></fonts>'
                   '<fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills><borders count="1"><border/></borders>'
                   '<cellStyleXfs count="1"><xf/></cellStyleXfs><cellXfs count="2"><xf/><xf fontId="1" applyFont="1"/></cellXfs></styleSheet>' % main)


# ------------------------------------------------------------------------------------ a picture of GIMP (.xcf): its visible layers as one picture
def xcf():
    sys.path.insert(0, '/usr/lib/paneless/foreign')
    import xcf as reader
    reader.Picture(SRC).image().save(OUT + 'png', compress_level=1)


if __name__ == '__main__':
    os.umask(0o077)
    {'msg': msg, 'mdb': mdb, 'xcf': xcf}[sys.argv[1]]()
