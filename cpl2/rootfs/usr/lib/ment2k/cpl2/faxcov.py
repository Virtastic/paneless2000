"""Cover pages.  Our own files (.cov) are JSON: a page and its objects, 100 units an inch from the middle of the page, y upwards, as Windows
2000's Cover Page Editor counts.  Its files (FAXCOVER-VER) can be opened too: they are read here field by field, nothing in them is run, every
number and length is checked and what is not understood ends the reading with a message.  Saving always writes our own format."""
import base64
import io
import json
import os
import re
import struct

FORMAT = 'Fax cover page'
KINDS = ('text', 'prop', 'line', 'rect', 'roundrect', 'ellipse', 'poly', 'image')
PAPERS = {'letter': (850, 1100), 'legal': (850, 1400), 'a4': (827, 1169)}
# the fields of the Insert menu: menu number -> (word in the file, what stands in the editor)
FIELDS = {1001: ('to_name', "{Recipient's Name}"), 1002: ('to_fax', "{Recipient's Fax #}"), 1012: ('from_name', "{Sender's Name}"), 1013: ('from_fax', "{Sender's Fax #}"),
          1014: ('company', "{Sender's Company}"), 1015: ('address', "{Sender's Address}"), 1016: ('title', "{Sender's Title}"), 1017: ('department', "{Sender's Department}"),
          1018: ('office', "{Sender's Office Location}"), 1019: ('home_phone', "{Sender's Home Telephone #}"), 1020: ('work_phone', "{Sender's Office Telephone #}"),
          1032: ('note', '{Note}'), 1021: ('subject', '{Subject}'), 1022: ('time', '{Date/Time Sent}'), 1023: ('pages', '{# of Pages}')}
SHOWN = dict(FIELDS.values())
LIMIT = 4 << 20


class BadCover(Exception):
    pass


def thing(kind, x, y, w, h, **k):
    """x, y: the upper left corner; w to the right, h downwards"""
    o = {'kind': kind, 'x': x, 'y': y, 'w': w, 'h': h, 'pen': kind not in ('text', 'prop'), 'width': 1, 'colour': '#000000', 'fill': None}
    if kind in ('text', 'prop'):
        o.update(text='', font='Tahoma', size=14, bold=False, italic=False, underline=False, strike=False, align='left', ink='#000000')
    if kind == 'prop':
        o['field'] = 'note'
    if kind == 'poly':
        o['points'] = []
    if kind == 'image':
        o['png'] = ''
    o.update(k)
    return o


def new():
    return {'format': FORMAT, 'version': 1, 'paper': 'letter', 'landscape': False, 'objects': []}


def size(doc):
    w, h = PAPERS[doc['paper']]
    return (h, w) if doc['landscape'] else (w, h)


# ------------------------------------------------------------------------------------------------ reading
def _num(v, lo=-5000, hi=5000):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi:
        raise BadCover('number')
    return v


def _colour(v):
    if v is not None and (not isinstance(v, str) or not re.fullmatch(r'#[0-9a-f]{6}', v)):
        raise BadCover('colour')
    return v


def picture(png):
    """a PNG as a cairo picture; its size is read before anything is unpacked"""
    import cairo
    if not isinstance(png, str) or len(png) > LIMIT:
        raise BadCover('picture')
    raw = base64.b64decode(png, validate=True)
    if raw[:8] != b'\x89PNG\r\n\x1a\n' or raw[12:16] != b'IHDR' or not all(0 < v <= 4000 for v in struct.unpack('>II', raw[16:24])):
        raise BadCover('picture')
    try:
        return cairo.ImageSurface.create_from_png(io.BytesIO(raw))
    except (cairo.Error, MemoryError, EOFError) as e:
        raise BadCover('picture') from e


def checked(d):
    if not isinstance(d, dict) or d.get('format') != FORMAT or not isinstance(d.get('objects'), list) or len(d['objects']) > 2000:
        raise BadCover('not a cover page')
    out = new()
    out['paper'] = d.get('paper') if d.get('paper') in PAPERS else 'letter'
    out['landscape'] = d.get('landscape') is True
    for o in d['objects']:
        if not isinstance(o, dict) or o.get('kind') not in KINDS:
            raise BadCover('object')
        n = thing(o['kind'], _num(o.get('x')), _num(o.get('y')), _num(o.get('w')), _num(o.get('h')), pen=o.get('pen') is True, width=_num(o.get('width', 1), 0, 100),
                  colour=_colour(o.get('colour')) or '#000000', fill=_colour(o.get('fill')))
        if n['kind'] in ('text', 'prop'):
            n.update(text=str(o.get('text', ''))[:20000], font=re.sub(r'[^\w .+-]', '', str(o.get('font', 'Tahoma')))[:64], size=_num(o.get('size', 14), 4, 400),
                     bold=o.get('bold') is True, italic=o.get('italic') is True, underline=o.get('underline') is True, strike=o.get('strike') is True,
                     align=o.get('align') if o.get('align') in ('left', 'center', 'right') else 'left', ink=_colour(o.get('ink')) or '#000000')
        if n['kind'] == 'prop':
            n['field'] = o.get('field') if o.get('field') in SHOWN else 'note'
        if n['kind'] == 'poly':
            p = o.get('points')
            if not isinstance(p, list) or len(p) > 500:
                raise BadCover('points')
            n['points'] = [[_num(a), _num(b)] for a, b in p]
        if n['kind'] == 'image':
            picture(o.get('png'))
            n['png'] = o['png']
        out['objects'].append(n)
    return out


def load(path):
    if os.path.getsize(path) > LIMIT:
        raise BadCover('too large')
    with open(path, 'rb') as f:
        raw = f.read(LIMIT + 1)
    if raw.startswith(b'FAXCOVER-VER'):
        return original(raw)
    try:
        return checked(json.loads(raw.decode('utf-8')))
    except (ValueError, TypeError, KeyError, RecursionError) as e:
        raise BadCover(str(e)) from e


def save(doc, path):
    tmp = path + '.new'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(checked(doc), f, indent=1)
    os.replace(tmp, path)


class Reader:
    def __init__(self, raw, at):
        self.raw, self.at = raw, at

    def take(self, fmt):
        n = struct.calcsize('<' + fmt)
        if self.at + n > len(self.raw):
            raise BadCover('it ends too early')
        v = struct.unpack_from('<' + fmt, self.raw, self.at)
        self.at += n
        return v if len(v) > 1 else v[0]

    def string(self):
        a, b, c, n = self.take('4B')
        if (a, b, c) != (0xFF, 0xFE, 0xFF):
            raise BadCover('text')
        if n == 0xFF:
            n = self.take('H')
            if n == 0xFFFF:
                n = self.take('I')
        if n > 20000 or self.at + 2 * n > len(self.raw):
            raise BadCover('text')
        s = self.raw[self.at:self.at + 2 * n].decode('utf-16-le', 'replace')
        self.at += 2 * n
        return s


IDS = [(r'recipient.*fax', 'to_fax'), (r'recipient', 'to_name'), (r'sender.*fax', 'from_fax'), (r'company', 'company'), (r'address', 'address'), (r'title', 'title'),
       (r'depart', 'department'), (r'office loc', 'office'), (r'home', 'home_phone'), (r'office|work|business', 'work_phone'), (r'sender', 'from_name'),
       (r'note', 'note'), (r'subject', 'subject'), (r'time|date', 'time'), (r'pages', 'pages')]
KIND = {b'CDrawLine': 'line', b'CDrawRect': 'rect', b'CDrawRoundRect': 'roundrect', b'CDrawEllipse': 'ellipse', b'CDrawPoly': 'poly', b'CDrawText': 'text', b'CFaxProp': 'prop'}


def original(raw):
    """a file of Windows 2000's Cover Page Editor: a metafile for the fax program, then the list of objects as its C++ library stores it"""
    first = min((m.start() for m in re.finditer(rb'CDraw(?:Line|Rect|RoundRect|Ellipse|Poly|Text)|CFaxProp', raw)), default=-1)
    if first < 8:
        raise BadCover('no objects')
    r = Reader(raw, first - 8)
    count = r.take('H')
    if not 0 < count <= 2000:
        raise BadCover('count')
    doc, seen = new(), [None]                                     # what the numbers of the file mean: classes and objects, in their order
    for _ in range(count):
        tag = r.take('H')
        if tag == 0xFFFF:
            _schema, n = r.take('HH')
            if n > 32 or r.at + n > len(raw):
                raise BadCover('class')
            kind = KIND.get(raw[r.at:r.at + n])
            r.at += n
            seen.append(kind)
        elif tag & 0x8000:
            kind = seen[tag & 0x7FFF] if (tag & 0x7FFF) < len(seen) else None
        else:
            kind = None
        if kind is None:
            raise BadCover('an object of an unknown kind')
        seen.append(None)
        x1, y1, x2, y2 = r.take('4i')
        pen, _style, width, _w, colour = r.take('HIiiI')
        brush, bstyle, bcolour, _hatch = r.take('HIII')
        hexa = lambda c: '#%02x%02x%02x' % (c & 255, c >> 8 & 255, c >> 16 & 255)        # noqa: E731
        o = thing(kind, x1, y1, x2 - x1, y1 - y2, pen=bool(pen), width=max(1, min(100, width)), colour=hexa(colour), fill=hexa(bcolour) if brush and bstyle != 1 else None)
        if kind == 'line':
            r.take('I')
            o['w'], o['h'] = [0 if abs(v) == 1 else v for v in (o['w'], o['h'])]      # its rectangle ends one behind the line
        elif kind in ('rect', 'roundrect', 'ellipse'):
            r.take('I')
        elif kind == 'poly':
            n = r.take('H')
            if n > 500:
                raise BadCover('points')
            o['points'] = [list(r.take('ii')) for _i in range(n)]
        else:
            r.take('I')
            f = r.take('5i8B')
            face = raw[r.at:r.at + 64].decode('utf-16-le', 'replace').split('\0')[0]
            r.at += 64
            ink = r.take('I')
            o['ink'] = hexa(ink) if ink & 0xFFFFFF != 1 else None             # 1: black or, on something black, white
            text = r.string()
            align = r.take('I')
            r.string()                                            # the same without the line's end
            o.update(font=face or 'Tahoma', size=max(4, min(400, abs(f[0]))), bold=f[4] >= 600, italic=bool(f[5]), underline=bool(f[6]), strike=bool(f[7]), text=text.replace('\r', '').rstrip('\n'),
                     align={1: 'center', 2: 'right'}.get(align & 3, 'left'))
            if kind == 'prop':
                r.take('H')
                o['field'] = next((v for k, v in IDS if re.search(k, text.lower())), 'note')
            if o['font'].lower() == 'marlett' and o['text'] and not o['text'].strip('i'):      # the round dots of that font: drawn, whatever fonts are there
                z, d = o['size'], o['size'] * .4
                doc['objects'] += [thing('ellipse', o['x'] + z * i + (z - d) / 2, o['y'] - (z - d) / 2, d, d, pen=False, fill=o['ink'] or '#000000') for i in range(len(o['text']))]
                continue
        doc['objects'].append(o)
    black = [o for o in doc['objects'] if o['fill'] == '#000000']
    for o in doc['objects']:
        if 'ink' in o and o['ink'] is None:
            o['ink'] = '#ffffff' if any(b['x'] <= o['x'] < b['x'] + b['w'] and b['y'] >= o['y'] > b['y'] - b['h'] for b in black) else '#000000'
    return checked(doc)


# ------------------------------------------------------------------------------------------------ drawing
def words(o, values=None):
    if o['kind'] == 'prop':
        return SHOWN[o['field']] if values is None else str(values.get(o['field']) or '')
    return o['text']


PICTURES = {}


def draw_object(cr, o, values=None):
    """in units, the origin in the middle of the page and y downwards already"""
    import gi
    gi.require_version('Pango', '1.0')
    gi.require_version('PangoCairo', '1.0')
    from gi.repository import Pango, PangoCairo
    rgb = lambda c: [int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)]                       # noqa: E731
    x, y, w, h = o['x'], -o['y'], o['w'], o['h']
    k = o['kind']
    if k in ('text', 'prop'):
        if o['fill']:
            cr.set_source_rgb(*rgb(o['fill']))
            cr.rectangle(x, y, w, h)
            cr.fill()
        cr.save()
        cr.rectangle(x, y - 1, max(w, 1), max(h, 1) + 1)                # a letter may touch the line above
        cr.clip()
        lay = PangoCairo.create_layout(cr)
        PangoCairo.context_set_resolution(lay.get_context(), 72)
        d = Pango.FontDescription.from_string(o['font'])
        d.set_absolute_size(o['size'] * Pango.SCALE)
        d.set_weight(Pango.Weight.BOLD if o['bold'] else Pango.Weight.NORMAL)
        d.set_style(Pango.Style.ITALIC if o['italic'] else Pango.Style.NORMAL)
        lay.set_font_description(d)
        a = Pango.AttrList()
        if o['underline']:
            a.insert(Pango.attr_underline_new(Pango.Underline.SINGLE))
        if o['strike']:
            a.insert(Pango.attr_strikethrough_new(True))
        lay.set_attributes(a)
        lay.set_width(int(w * Pango.SCALE))
        lay.set_wrap(Pango.WrapMode.WORD_CHAR)
        lay.set_alignment({'left': Pango.Alignment.LEFT, 'center': Pango.Alignment.CENTER, 'right': Pango.Alignment.RIGHT}[o['align']])
        lay.set_text(words(o, values), -1)
        cr.set_source_rgb(*rgb(o['ink']))
        cr.move_to(x, y)
        PangoCairo.show_layout(cr, lay)
        cr.restore()
    elif k == 'image':
        import cairo
        im = PICTURES.get(o['png']) or picture(o['png'])
        if len(PICTURES) > 40:
            PICTURES.clear()
        PICTURES[o['png']] = im
        cr.save()
        cr.translate(x, y)
        cr.scale(w / im.get_width() or 1, h / im.get_height() or 1)
        cr.set_source_surface(im, 0, 0)
        cr.get_source().set_filter(cairo.FILTER_BEST)
        cr.paint()
        cr.restore()
    else:
        path(cr, o)
        if o['fill'] and k != 'line':
            cr.set_source_rgb(*rgb(o['fill']))
            cr.fill_preserve()
        if o['pen']:
            cr.set_source_rgb(*rgb(o['colour']))
            cr.set_line_width(max(.5, o['width']))
            cr.stroke()
        cr.new_path()
        return
    if o['pen']:
        cr.set_source_rgb(*rgb(o['colour']))
        cr.set_line_width(max(.5, o['width']))
        cr.rectangle(x, y, w, h)
        cr.stroke()


def path(cr, o):
    import math
    x, y, w, h = o['x'], -o['y'], o['w'], o['h']
    k = o['kind']
    cr.new_path()
    if k == 'line':
        cr.move_to(x, y)
        cr.line_to(x + w, y + h)
    elif k == 'ellipse':
        if w and h:
            cr.save()
            cr.translate(x + w / 2, y + h / 2)
            cr.scale(abs(w) / 2, abs(h) / 2)
            cr.arc(0, 0, 1, 0, 2 * math.pi)
            cr.restore()
    elif k == 'roundrect':
        r = min(abs(w), abs(h), 32) / 2
        for cx, cy, a in ((x + w - r, y + r, -90), (x + w - r, y + h - r, 0), (x + r, y + h - r, 90), (x + r, y + r, 180)):
            cr.arc(cx, cy, r, math.radians(a), math.radians(a + 90))
        cr.close_path()
    elif k == 'poly':
        for px, py in o['points']:
            cr.line_to(px, -py)
        if o['points']:
            cr.close_path()
    else:
        cr.rectangle(x, y, w, h)


def draw(cr, doc, values=None):
    """cr: 100 units an inch from the page's upper left corner"""
    w, h = size(doc)
    cr.save()
    cr.translate(w / 2, h / 2)
    for o in doc['objects']:
        draw_object(cr, o, values)
    cr.restore()


def pdf(doc, values, out):
    import cairo
    import gi
    gi.require_version('Pango', '1.0')
    gi.require_version('PangoCairo', '1.0')
    w, h = size(doc)
    s = cairo.PDFSurface(out, w * .72, h * .72)
    cr = cairo.Context(s)
    cr.scale(.72, .72)
    draw(cr, doc, values)
    s.finish()
