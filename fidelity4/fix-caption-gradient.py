#!/usr/bin/env python3
"""PANELESS fidelity4: Windows 2000 caption gradient for the Redmond97 Millennium marco theme.

usage: fix-caption-gradient.py THEME_DIR     (e.g. "/usr/share/themes/Redmond97 Millennium")

Win2K fills the caption gradient from the caption's left edge to 2 px before the first caption
button, and paints the button area in the solid end colour (#A6CAF0 active, #C0C0C0 inactive).
The theme ramps the gradient over the whole caption width, so the buttons sit on a darker ramp
and the title area is lighter than in Win2K.

Win2K also starts the ramp at the title text, after the caption icon: the icon cell is solid start
colour (#0A246A / #808080). Captions without an icon (dialogs) ramp from the caption's left edge.

marco's theme format has no variable for "where the buttons start", but the title piece is
exactly the caption between the icon (menu button) and the first right-hand button. So, per
frame style:
  * title piece: the gradient again, ending at the title piece's right edge = 1 px left of the
    first button's 17 px cell = 2 px left of its face, as in Win2K. It starts at the title
    piece's left edge in styles with an icon, and at the caption's left edge (a negative x: the
    menu button and left edge widths are constants of the frame geometry) in dialog styles.
    Dialog styles draw their title text in the titlebar piece, so the text is drawn again on top
    at the same position (the part left of the title piece stays from the titlebar piece).
  * caption buttons (close, maximize/restore, minimize, "?"): the whole cell is first filled
    with the end colour, the icon cell (menu button) with the start colour; the cells are made
    18 px high (caption height) so the rows above and below the 14 px button face are covered
    too, and the old artwork is included 1 px lower, at its old place.
  * right_titlebar_edge piece: end colour up to the frame.
In dialog styles the caption's first 18 px keep the old full-width ramp: there the two ramps
differ by at most 1 colour level. Utility (tool window) styles are not changed.

A second step draws the greyed Close of questions with only Yes and No ("unabove" button, marco patch 1016) and the greyed Maximize of windows that have only Minimize (Calculator, Sound Recorder, Volume Control): the
"unstick" button of every caption, which marco +paneless11 (patch 1012) puts in Maximize's place. DrawFrameControl(DFCS_INACTIVE):
the sign in the shadow colour with a white copy one pixel to the right and below.

Edits metacity-1/metacity-theme-3.xml in place (marco prefers -3; -1 is unused when -3 exists).
Idempotent (marker comment). Run it after helpbtn/make-theme3.py and wmpolish/fix-frames.py.
"""
import copy
import os
import re
import sys
import xml.etree.ElementTree as ET

MARK = 'PANELESS fidelity4/fix-caption-gradient.py: Win2K caption gradient ends at the buttons'
RIGHT_FUNCS = ('close', 'maximize', 'minimize', 'appmenu')
ALL_FUNCS = RIGHT_FUNCS + ('menu',)
MARK_GREY = 'PANELESS fidelity4/fix-caption-gradient.py: greyed Maximize in the unstick button'
STATES = ('normal', 'pressed', 'prelight')
SKIP_STYLES = ('utility_focused_style', 'utility_unfocused_style', 'border_style')
# geometries whose buttons become caption-high cells: name -> (button_height, border top, bottom)
CELL = {'normal_geometry': (18, 3, 0), 'fixed_geometry': (18, 3, 0), 'borderless_geometry': (18, 0, 0)}


def die(msg):
    sys.exit('fix-caption-gradient: ' + msg)


def write(path, head, root):
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write(head + ET.tostring(root, encoding='unicode') + '\n')
    os.replace(tmp, path)


def grey_maximize(theme_dir):
    """Every style with a Maximize button of its own gets the greyed one, made from the same pixels, as its "unstick" button."""
    path = os.path.join(theme_dir, 'metacity-1', 'metacity-theme-3.xml')
    src = open(path, encoding='utf-8').read()
    if MARK_GREY in src:
        print('fix-caption-gradient: greyed Maximize already there')
        return
    head = src[:src.index('<metacity_theme')]
    root = ET.fromstring(src, parser=ET.XMLParser(target=ET.TreeBuilder(insert_comments=True)))
    lists = {d.get('name'): d for d in root.findall('draw_ops')}
    made = {}

    def grey(name):
        if name in made:
            return made[name]
        px = {}                                       # the button's picture, read back from its one-pixel-high rectangles
        for r in lists[name].findall('rectangle'):
            for x in range(int(r.get('width'))):
                for y in range(int(r.get('height'))):
                    px[int(r.get('x')) + x, int(r.get('y')) + y] = r.get('color').lower()
        sign = [p for p, c in px.items() if c == '#000000']
        if len(sign) < 20 or len(px) < 200:
            die('no Maximize picture in ' + name)
        px.update({p: '#d4d0c8' for p in sign})
        px.update({(x + 1, y + 1): '#ffffff' for x, y in sign})
        px.update({p: '#808080' for p in sign})
        d = ET.Element('draw_ops', {'name': 'paneless_grey_' + name})
        d.text = '\n\t\t'
        d.tail = '\n'
        for y in sorted({p[1] for p in px}):
            xs = sorted(x for x, yy in px if yy == y)
            i = 0
            while i < len(xs):
                j = i
                while j + 1 < len(xs) and xs[j + 1] == xs[j] + 1 and px[xs[j + 1], y] == px[xs[i], y]:
                    j += 1
                ET.SubElement(d, 'rectangle', {'color': px[xs[i], y], 'x': str(xs[i]), 'y': str(y), 'width': str(j - i + 1),
                                               'height': '1', 'filled': 'true'}).tail = '\n\t\t'
                i = j + 1
        made[name] = d
        return d

    n = c = 0
    for s in root.findall('frame_style'):
        b = next((b for b in s.findall('button') if b.get('function') == 'close' and b.get('state') == 'normal'), None)
        inc = b.find('draw_ops/include') if b is not None else None
        if inc is not None and s.get('name') not in SKIP_STYLES:
            for old in [b2 for b2 in s.findall('button') if b2.get('function') == 'unabove']:
                s.remove(old)
            for state in ('normal', 'pressed'):
                g = copy.deepcopy(b)
                g.set('function', 'unabove')
                g.set('state', state)
                g.find('draw_ops/include').set('name', grey(inc.get('name')).get('name'))
                s.append(g)
            c += 1
        if s.get('name') in SKIP_STYLES or 'maximized' in s.get('name'):      # a maximized window can be restored: never greyed
            continue
        b = next((b for b in s.findall('button') if b.get('function') == 'maximize' and b.get('state') == 'normal'), None)
        inc = b.find('draw_ops/include') if b is not None else None
        if inc is None:
            continue
        for old in [b2 for b2 in s.findall('button') if b2.get('function') == 'unstick']:
            s.remove(old)
        for state in ('normal', 'pressed'):
            g = copy.deepcopy(b)
            g.set('function', 'unstick')
            g.set('state', state)
            g.find('draw_ops/include').set('name', grey(inc.get('name')).get('name'))
            s.append(g)
        n += 1
    if not n:
        die('no style with a Maximize button')
    first = list(root).index(root.find('frame_style'))
    cm = ET.Comment(' ' + MARK_GREY + ' ')
    cm.tail = '\n'
    for i, d in enumerate([cm] + list(made.values())):
        root.insert(first + i, d)
    write(path, head, root)
    print('fix-caption-gradient: greyed Maximize in %d styles, greyed Close in %d, %d pictures' % (n, c, len(made)))


def ellipsis(theme_dir):
    """a title that does not fit ends in "..." in front of the buttons, as DrawCaption does it; marco lets it run under them"""
    path = os.path.join(theme_dir, 'metacity-1', 'metacity-theme-3.xml')
    src = open(path, encoding='utf-8').read()
    if 'ellipsize_width' in src:
        return

    def piece(m):
        return re.sub(r'<title x="([^"]*)"', lambda t: '<title version="&gt;= 3.1" ellipsize_width="width-(%s)-2" x="%s"' % (t[1], t[1]), m[0])
    new = re.sub(r'<piece position="title">.*?</piece>', piece, src, flags=re.S)
    open(path, 'w', encoding='utf-8').write(new)
    print('fix-caption-gradient: long titles end in "..." (%d)' % new.count('ellipsize_width'))


def main(theme_dir):
    path = os.path.join(theme_dir, 'metacity-1', 'metacity-theme-3.xml')
    src = open(path, encoding='utf-8').read()
    if MARK in src:
        print('fix-caption-gradient: already applied')
        return
    head = src[:src.index('<metacity_theme')]
    root = ET.fromstring(src, parser=ET.XMLParser(target=ET.TreeBuilder(insert_comments=True)))

    geoms = {g.get('name'): g for g in root.findall('frame_geometry')}
    styles = {s.get('name'): s for s in root.findall('frame_style')}

    def gval(geom, name, default=0):
        g = geoms[geom]
        while g is not None:
            for d in g.findall('distance'):
                if d.get('name') == name:
                    return int(d.get('value'))
            g = geoms.get(g.get('parent')) if g.get('parent') else None
        return default

    def gborder(geom, name):
        g = geoms[geom]
        while g is not None:
            for b in g.findall('border'):
                if b.get('name') == name:
                    return {k: int(b.get(k)) for k in ('left', 'right', 'top', 'bottom')}
            g = geoms.get(g.get('parent')) if g.get('parent') else None
        return {'left': 0, 'right': 0, 'top': 0, 'bottom': 0}

    def chain(s):
        out = []
        while s is not None:
            out.append(s)
            s = styles.get(s.get('parent')) if s.get('parent') else None
        return out

    def find_piece(s, pos):
        for st in chain(s):
            for p in st.findall('piece'):
                if p.get('position') == pos:
                    return st, p
        return None, None

    def find_button(s, func, state):
        for st in chain(s):
            for b in st.findall('button'):
                if b.get('function') == func and b.get('state') == state:
                    return st, b
        return None, None

    def geometry(s):
        for st in chain(s):
            if st.get('geometry'):
                return st.get('geometry')
        die('no geometry for ' + s.get('name'))

    def gradient(s):
        st, tb = find_piece(s, 'titlebar')
        if tb is None:
            return None
        g = tb.find('draw_ops/gradient')
        return g

    def sub_height(expr, tbt, tbb):
        return re.sub(r'\bheight\b', '(height+%d)' % (tbt + tbb), expr)

    named = []                       # new top-level <draw_ops name=...>
    counter = [0]

    def named_copy(ops):
        counter[0] += 1
        name = 'paneless_f4_button_%d' % counter[0]
        d = ET.Element('draw_ops', {'name': name})
        d.text = '\n\t\t'
        for op in list(ops):
            d.append(copy.deepcopy(op))
        d.tail = '\n'
        named.append(d)
        return name

    def end_colour(s):
        g = gradient(s)
        return g.findall('color')[-1].get('value') if g is not None else None

    def start_colour(s):
        g = gradient(s)
        return g.findall('color')[0].get('value') if g is not None else None

    def has_icon(s):
        _, b = find_button(s, 'menu', 'normal')
        ops = b.find('draw_ops') if b is not None else None
        return ops is not None and any(not callable(c.tag) for c in ops)

    def fill_for(s, func):
        if func in RIGHT_FUNCS:
            return end_colour(s)
        return start_colour(s) if has_icon(s) else None

    def make_button(orig, fill):
        """New button element: [end-colour fill] + the old artwork 1 px lower (caption-high cell)."""
        b = ET.Element('button', dict(orig.attrib))
        b.text = '\n\t\t\t'
        b.tail = '\n\t\t'
        ops = ET.SubElement(b, 'draw_ops')
        ops.text = '\n\t\t\t\t'
        ops.tail = '\n\t\t'
        old = orig.find('draw_ops')
        if fill:
            r = ET.SubElement(ops, 'rectangle', {'color': fill, 'x': '0', 'y': '0', 'width': 'width',
                                                 'height': 'height', 'filled': 'true'})
            r.tail = '\n\t\t\t\t'
        if old is not None and len([c for c in old if not callable(c.tag)]):
            inc = ET.SubElement(ops, 'include', {'name': named_copy(old), 'x': '0', 'y': '1',
                                                 'width': 'width', 'height': 'height-2'})
            inc.tail = '\n\t\t\t'
        return b

    # remember each style's original buttons before anything changes
    orig_buttons = {}
    for name, s in styles.items():
        for func in ALL_FUNCS:
            for state in STATES:
                st, b = find_button(s, func, state)
                if b is not None:
                    orig_buttons[(name, func, state)] = (st.get('name'), copy.deepcopy(b))

    n_title = n_btn = 0
    for name, s in styles.items():
        if name in SKIP_STYLES:
            continue
        geom = geometry(s)
        if geom not in CELL:
            continue
        g = gradient(s)
        if g is None:
            continue
        end = end_colour(s)
        tb = gborder(geom, 'title_border')
        bb = gborder(geom, 'button_border')
        tx = gval(geom, 'left_titlebar_edge') + bb['left'] + gval(geom, 'button_width') + bb['right'] + tb['left']
        gx = int(g.get('x'))
        gy = int(g.get('y'))
        if g.get('width') not in ('width-%d' % (2 * gx), 'width-0', 'width'):
            die('unexpected gradient width %r in %s' % (g.get('width'), name))
        gh = sub_height(g.get('height'), tb['top'], tb['bottom'])
        L = tx - gx                  # caption left edge, in title-piece coordinates: x = -L
        if has_icon(s):
            L = 0                    # Win2K: the ramp starts after the icon

        # ---- title piece: gradient from the caption's left edge to the title piece's right edge
        _, tpiece = find_piece(s, 'title')
        _, tbpiece = find_piece(s, 'titlebar')
        text_ops = []
        if tpiece is not None:
            text_ops = [copy.deepcopy(o) for o in tpiece.findall('draw_ops/title')]
            if has_icon(s) and geom != 'borderless_geometry':
                for o in text_ops:   # beside an icon the text lies 1 px further left and higher (14 real screenshots)
                    if (o.get('x'), o.get('y')) == ('3', '(height-title_height)/2'):
                        o.set('x', '2')
                        o.set('y', '(height-title_height)/2-1')
        if not text_ops:             # dialog styles: the title is drawn in the titlebar piece
            for o in tbpiece.findall('draw_ops/title'):
                o2 = copy.deepcopy(o)
                o2.set('x', '(%s)-%d' % (o.get('x'), tx))
                o2.set('y', '(%s)-%d' % (sub_height(o.get('y'), tb['top'], tb['bottom']), tb['top']))
                text_ops.append(o2)
        for p in [p for p in s.findall('piece') if p.get('position') == 'title']:
            s.remove(p)
        p = ET.Element('piece', {'position': 'title'})
        p.text = '\n\t\t\t'
        p.tail = '\n\t\t'
        ops = ET.SubElement(p, 'draw_ops')
        ops.text = '\n\t\t\t\t'
        ops.tail = '\n\t\t'
        ng = ET.SubElement(ops, 'gradient', {'type': 'horizontal', 'x': '0-%d' % L, 'y': str(gy - tb['top']),
                                             'width': 'width+%d' % L, 'height': gh})
        ng.text = '\n\t\t\t\t\t'
        ng.tail = '\n\t\t\t\t'
        for c in g.findall('color'):
            c2 = ET.SubElement(ng, 'color', {'value': c.get('value')})
            c2.tail = '\n\t\t\t\t\t'
        c2.tail = '\n\t\t\t\t'
        for o in text_ops:
            o.tail = '\n\t\t\t\t'
            ops.append(o)
        ops[-1].tail = '\n\t\t\t'
        s.append(p)

        # ---- right_titlebar_edge: end colour up to the frame
        for p in [p for p in s.findall('piece') if p.get('position') == 'right_titlebar_edge']:
            s.remove(p)
        p = ET.Element('piece', {'position': 'right_titlebar_edge'})
        p.text = '\n\t\t\t'
        p.tail = '\n\t\t'
        ops = ET.SubElement(p, 'draw_ops')
        ops.text = '\n\t\t\t\t'
        ops.tail = '\n\t\t'
        r = ET.SubElement(ops, 'rectangle', {'color': end, 'x': '0', 'y': str(gy - tb['top']),
                                             'width': 'width-%d' % gx, 'height': gh, 'filled': 'true'})
        r.tail = '\n\t\t\t'
        s.append(p)
        n_title += 1

        # ---- buttons: own ones are rewritten; inherited ones are copied in when the fill differs
        for func in ALL_FUNCS:
            fill = fill_for(s, func)
            for state in STATES:
                key = (name, func, state)
                if key not in orig_buttons:
                    continue
                owner, ob = orig_buttons[key]
                if owner != name:
                    owner_style = styles[owner]
                    same_fill = fill_for(owner_style, func) == fill
                    same_geom = geometry(owner_style) in CELL
                    if same_fill and same_geom and owner not in SKIP_STYLES:
                        continue         # the owner's rewritten button is right for us too
                for b in [b for b in s.findall('button') if b.get('function') == func and b.get('state') == state]:
                    s.remove(b)
                s.append(make_button(ob, fill))
                n_btn += 1

    # ---- caption-high button cells (rows of the whole caption, artwork drawn 1 px lower)
    for gname, (h, top, bottom) in CELL.items():
        gm = geoms.get(gname)
        if gm is None:
            continue
        for d in gm.findall('distance'):
            if d.get('name') == 'button_height':
                d.set('value', str(h))
        for b in gm.findall('border'):
            if b.get('name') == 'button_border':
                b.set('top', str(top))
                b.set('bottom', str(bottom))

    # named draw_ops go before the first frame_style (they must be defined before use)
    first = list(root).index(root.find('frame_style'))
    cm = ET.Comment(' ' + MARK + ' ')
    cm.tail = '\n'
    for i, d in enumerate([cm] + named):
        root.insert(first + i, d)

    write(path, head, root)
    print('fix-caption-gradient: %d styles, %d buttons, %d named artwork lists' % (n_title, n_btn, len(named)))


if __name__ == '__main__':
    if len(sys.argv) != 2:
        die('usage: fix-caption-gradient.py THEME_DIR')
    main(sys.argv[1])
    grey_maximize(sys.argv[1])
    ellipsis(sys.argv[1])
