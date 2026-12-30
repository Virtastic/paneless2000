"""The Chart Wizard of Excel 2000, and its first two pages as the boxes Chart Type and Source Data (see boxes.py and xlboxes.py; the
work is done by Office, share/extensions/paneless-office, pythonpath/paneless_xlchart.py).  Written by us; places and sizes were read from
pictures of the original windows, and the little pictures of the types are drawn here, no file of Office is used."""
import math

from boxes import (Box, ChartLocation, ChartOptions, btn, fill_list, rows, say, w2kdlg, Gtk, Gdk, GLib, GdkPixbuf, cairo,
                   fill, edge, rgb, BLACK, FACE, SHADOW, HILIGHT, WINDOW)
from pages import text, check, radio, edit, combo, lst, box, area
from xlboxes import Assistant, XBox, lines, picked, ref

A, B, C, D = (153, 153, 255), (153, 51, 102), (255, 255, 204), (204, 255, 255)
NAVY, PINK, YELLOW = (0, 0, 128), (255, 0, 255), (255, 255, 0)
SOLID = ('column', 'bar', 'column')

SAYS = {
    'Column': ('Clustered Column. Compares values across categories.', 'Stacked Column. Compares the contribution of each value to a total across categories.',
               '100% Stacked Column. Compares the percentage each value contributes to a total across categories.', 'Clustered column with a 3-D visual effect.',
               'Stacked column with a 3-D visual effect.', '100% Stacked column with a 3-D visual effect.', '3-D Column. Compares values across categories and across series.'),
    'Bar': ('Clustered Bar. Compares values across categories.', 'Stacked Bar. Compares the contribution of each value to a total across categories.',
            '100% Stacked Bar. Compares the percentage each value contributes to a total across categories.', 'Clustered bar with a 3-D visual effect.',
            'Stacked bar with a 3-D visual effect.', '100% Stacked bar with a 3-D visual effect.'),
    'Line': ('Line. Displays trend over time or categories.', 'Stacked Line. Displays the trend of the contribution of each value over time or categories.',
             '100% Stacked Line. Displays the trend of the percentage each value contributes over time or categories.', 'Line with markers displayed at each data value.',
             'Stacked line with markers displayed at each data value.', '100% Stacked line with markers displayed at each data value.', '3-D Line. Line with a 3-D visual effect.'),
    'Pie': ('Pie. Displays the contribution of each value to a total.', 'Pie with a 3-D visual effect.', 'Pie of Pie. Pie with user-defined values extracted and combined into a second pie.',
            'Exploded Pie. Displays the contribution of each value to a total while emphasizing individual values.', 'Exploded pie with a 3-D visual effect.',
            'Bar of Pie. Pie with user-defined values extracted and combined into a stacked bar.'),
    'XY (Scatter)': ('Scatter. Compares pairs of values.', 'Scatter with data points connected by smoothed Lines.', 'Scatter with data points connected by smoothed Lines without markers.',
                     'Scatter with data points connected by lines.', 'Scatter with data points connected by lines without markers.'),
    'Area': ('Area. Displays the trend of values over time or categories.', 'Stacked Area. Displays the trend of the contribution of each value over time or categories.',
             '100% Stacked Area. Displays the trend of the percentage each value contributes over time or categories.', 'Area with a 3-D visual effect.',
             'Stacked area with a 3-D visual effect.', '100% Stacked area with a 3-D visual effect.'),
    'Doughnut': ('Doughnut. Like a pie chart, but can contain multiple series.', 'Exploded Doughnut.'),
    'Radar': ('Radar. Displays changes in values relative to a center point.', 'Radar with markers at each data value.', 'Filled Radar. Radar with the area covered by a data series filled with a color.'),
    'Surface': ('3-D Surface. Shows trends in values across two dimensions in a continuous curve.', 'Wireframe 3-D Surface. 3-D Surface chart without color.', 'Contour. Surface chart viewed from above.',
                'Wireframe Contour. Contour chart without color.'),
    'Bubble': ('Bubble. Compares sets of three values. Like a scatter chart with the third value displayed as the size of the bubble marker.', 'Bubble with a 3-D visual effect.'),
    'Stock': ('High-Low-Close. Requires three series of values in this order.', 'Open-High-Low-Close. Requires four series of values in this order.', 'Volume-High-Low-Close. Requires four series of values in this order.',
              'Volume-Open-High-Low-Close. Requires five series of values in this order.'),
}
for _n, _t in (('Cylinder', 'cylindrical'), ('Cone', 'conical'), ('Pyramid', 'pyramid')):
    SAYS[_n] = ('Column with a %s shape.' % _t, 'Stacked column with a %s shape.' % _t, '100%% stacked column with a %s shape.' % _t, 'Bar with a %s shape.' % _t, 'Stacked bar with a %s shape.' % _t,
                '100%% stacked bar with a %s shape.' % _t, '3-D Column with a %s shape.' % _t)
KINDS = list(SAYS)
MISSING = {('Surface', i) for i in range(4)} | {('Bubble', 1)}
GONE = 'This type of chart is not available.'
CUSTOM = {
    'B&W Column': 'A column chart in black, white and gray.',
    'Columns with Depth': 'A clustered column chart with a 3-D visual effect.',
    'Line - Column': 'Classic combination chart. Plots a column chart with a line series.',
    'Line - Column on 2 Axes': 'Classic combination chart. Series are plotted on two axes as column and line.',
    'Lines on 2 Axes': 'A line chart with series plotted on two axes.',
    'Pie Explosion': 'A pie chart with exploded slices, a 3-D visual effect and percentages.',
    'Smooth Lines': 'A line chart with smoothed lines.',
    'Stack of Colors': 'A column chart that shows the relative percentage of each series, without gaps.',
}


# ---- the little pictures

def poly(cr, pts, c, line=BLACK):
    cr.move_to(*pts[0])
    for p in pts[1:]:
        cr.line_to(*p)
    cr.close_path()
    rgb(cr, c)
    if line is None:
        cr.fill()
        return
    cr.fill_preserve()
    rgb(cr, line)
    cr.set_line_width(1)
    cr.stroke()


def dark(c, k=.6):
    return tuple(int(x * k) for x in c)


def path(cr, pts, c, smooth=False):
    rgb(cr, c)
    cr.set_line_width(1)
    p = [(x + .5, y + .5) for x, y in pts]
    cr.move_to(*p[0])
    for i in range(1, len(p)):
        if smooth:
            a, b = p[max(0, i - 2)], p[min(len(p) - 1, i + 1)]
            cr.curve_to(p[i - 1][0] + (p[i][0] - a[0]) / 6, p[i - 1][1] + (p[i][1] - a[1]) / 6, p[i][0] - (b[0] - p[i - 1][0]) / 6, p[i][1] - (b[1] - p[i - 1][1]) / 6, *p[i])
        else:
            cr.line_to(*p[i])
    cr.stroke()


def dots(cr, pts, c, n=3):
    for x, y in pts:
        fill(cr, x - n // 2, y - n // 2, n, n, c)


def brick(cr, x, y, w, h, c, deep, shape='', turned=False):
    """a bar, standing on y; deep = how far it goes back"""
    if shape in ('Cone', 'Pyramid'):
        tip = (x + w / 2, y - h) if not turned else (x + w, y - h / 2)
        a, b = ((x, y), (x + w, y)) if not turned else ((x, y - h), (x, y))
        poly(cr, [a, tip, b], c)
        if shape == 'Pyramid':
            poly(cr, [b, tip, (b[0] + 3, b[1] - 3)], dark(c))
        return
    poly(cr, [(x + .5, y - h + .5), (x + w + .5, y - h + .5), (x + w + .5, y + .5), (x + .5, y + .5)], c)
    if shape == 'Cylinder':
        cr.save()
        if turned:
            cr.translate(x + w + .5, y - h / 2 + .5); cr.scale(2, max(1, h / 2))
        else:
            cr.translate(x + w / 2 + .5, y - h + .5); cr.scale(max(1, w / 2), 2)
        cr.arc(0, 0, 1, 0, 2 * math.pi)
        cr.restore()
        rgb(cr, c); cr.fill_preserve(); rgb(cr, BLACK); cr.set_line_width(1); cr.stroke()
    elif deep:
        k = deep
        poly(cr, [(x + .5, y - h + .5), (x + k + .5, y - h - k + .5), (x + w + k + .5, y - h - k + .5), (x + w + .5, y - h + .5)], dark(c, .85))
        poly(cr, [(x + w + .5, y - h + .5), (x + w + k + .5, y - h - k + .5), (x + w + k + .5, y - k + .5), (x + w + .5, y + .5)], dark(c))


def cage(cr, W, H):
    """the edges of a room"""
    path(cr, [(8, H - 8), (8, 14), (15, 7), (W - 8, 7), (W - 8, H - 15), (W - 15, H - 8), (8, H - 8)], (128, 128, 128))
    path(cr, [(8, H - 8), (15, H - 15), (W - 8, H - 15)], (128, 128, 128))
    path(cr, [(15, H - 15), (15, 7)], (128, 128, 128))


def axes(cr, W, H):
    path(cr, [(7, 8), (7, H - 7), (W - 6, H - 7)], BLACK)


def columns(cr, W, H, how, deep, turned, shape=''):
    pad = 9
    if how == 0:
        sets = [[(22, A)], [(46, B)], None, [(36, A)], [(28, B)]]
    elif how == 1:
        sets = [[(22, A), (9, B)], None, [(15, A), (23, B)], None, [(20, A), (23, B)]]
    else:
        sets = [[(24, A), (16, B), (6, C)], None, [(14, A), (22, B), (10, C)], None, [(18, A), (14, B), (14, C)]]
    room = (W if not turned else H) - 2 * pad - deep
    n = sum(1 for s in sets if s)
    w = (room - 3 * sum(1 for s in sets if not s)) // n - (0 if how == 0 else 1)
    k = ((H if not turned else W) - 2 * pad - deep) / 47
    at = pad
    for s in sets:
        if s is None:
            at += 4
            continue
        base = 0
        for h, c in s:
            h = int(h * k)
            if turned:
                brick(cr, 8 + base, at + w + deep, h, w - 1, c, deep, shape, True)
            else:
                brick(cr, at, H - 8 - base, w - 1, h, c, deep, shape)
            base += h
        at += w


def rows_of_columns(cr, W, H, shape):
    for j, c in ((1, B), (0, A)):
        for i, h in enumerate((14, 24, 30) if j else (18, 11, 16)):
            brick(cr, 12 + 13 * i + 10 * j, H - 9 - 10 * j, 7, h, c, 3, shape)


def slices(cr, x, y, r, parts, out=0, flat=1.0, high=0, hole=0):
    total, a = sum(p[0] for p in parts), -math.pi / 2
    arcs = []
    for v, c in parts:
        b = a + 2 * math.pi * v / total
        m = (a + b) / 2
        arcs.append((a, b, x + out * math.cos(m), y + out * math.sin(m) * flat, c))
        a = b
    for up in ((high, 0) if high else (0,)):
        for a, b, cx, cy, c in arcs:
            cr.save(); cr.translate(cx, cy + up); cr.scale(1, flat); cr.move_to(hole * math.cos(a), hole * math.sin(a)); cr.arc(0, 0, r, a, b)
            if hole:
                cr.arc_negative(0, 0, hole, b, a)
            cr.close_path(); cr.restore()
            rgb(cr, c if not up else dark(c)); cr.fill_preserve(); rgb(cr, BLACK); cr.set_line_width(1); cr.stroke()


def star(cr, x, y, r, values, c, marks=False, full=False):
    p = [(x + r * v * math.cos(-math.pi / 2 + 2 * math.pi * i / 5), y + r * v * math.sin(-math.pi / 2 + 2 * math.pi * i / 5)) for i, v in enumerate(values)]
    if full:
        poly(cr, p, c)
    else:
        path(cr, [(a - .5, b - .5) for a, b in p + p[:1]], c)
    if marks:
        dots(cr, [(int(a), int(b)) for a, b in p], c)


def tile(cr, kind, i, W=66, H=60):
    cr.set_antialias(cairo.ANTIALIAS_NONE)
    lx = [8, 17, 26, 35, 44, 53]
    if kind in ('Column', 'Bar', 'Cylinder', 'Cone', 'Pyramid'):
        shape = kind if kind in ('Cylinder', 'Cone', 'Pyramid') else ''
        turned = kind == 'Bar' or bool(shape) and 3 <= i < 6
        solid = bool(shape) or i >= 3
        if i == 6:
            cage(cr, W, H)
            rows_of_columns(cr, W, H, shape)
            return
        axes(cr, W, H)
        columns(cr, W, H, i % 3, 3 if solid else 0, turned, shape)
    elif kind == 'Line':
        if i == 6:
            cage(cr, W, H)
            for p, c in (((22, 20), (32, 30), (40, 12), (52, 22)), B), (((12, 40), (24, 28), (36, 46), (48, 34)), A):
                for (x, y), (x2, y2) in zip(p, p[1:]):
                    poly(cr, [(x, y), (x + 6, y - 5), (x2 + 6, y2 - 5), (x2, y2)], c)
            return
        axes(cr, W, H)
        a, b = [(38, 30, 22, 14, 26, 32), (28, 16, 20, 30, 18, 24)] if i % 3 == 0 else [(40, 28, 34, 44, 38, 42), (24, 10, 14, 20, 16, 22)] if i % 3 == 1 else [(38, 26, 32, 40, 30, 36), (10,) * 6]
        for ys, c in ((b, PINK), (a, NAVY)):
            p = list(zip(lx, ys))
            path(cr, p, c)
            if i >= 3:
                dots(cr, p, c)
    elif kind == 'XY (Scatter)':
        axes(cr, W, H)
        if i == 0:
            dots(cr, [(14, 14), (25, 38), (38, 40), (55, 14)], PINK, 4); dots(cr, [(29, 20), (42, 28), (45, 16), (22, 44)], NAVY, 4)
            return
        a = [(12, 18), (26, 40), (40, 40), (56, 14)]
        b = [(12, 48), (24, 26), (36, 14), (48, 22), (46, 40)] if i < 3 else [(12, 48), (34, 18), (44, 28), (50, 46), (56, 20)]
        path(cr, a, PINK, i < 3); path(cr, b, NAVY, i < 3)
        if i in (1, 3):
            dots(cr, a, PINK); dots(cr, b, NAVY)
    elif kind == 'Pie':
        parts = [(20, A), (28, B), (22, C), (30, D)]
        cr.set_antialias(cairo.ANTIALIAS_GRAY)
        if i in (2, 5):
            slices(cr, 22, 30, 15, [(30, A), (38, B), (32, C)])
            path(cr, [(28, 16), (45, 20 if i == 2 else 17)], BLACK); path(cr, [(28, 44), (45, 40 if i == 2 else 43)], BLACK)
            if i == 2:
                slices(cr, 50, 30, 9, [(40, D), (60, B)])
            else:
                for k, c in enumerate((D, C, B)):
                    poly(cr, [(45, 17 + 9 * k), (56, 17 + 9 * k), (56, 26 + 9 * k), (45, 26 + 9 * k)], c)
            return
        slices(cr, 33, 27 if i in (1, 4) else 30, 19 if i > 2 else 22, parts, 4 if i > 2 else 0, .55 if i in (1, 4) else 1, 7 if i in (1, 4) else 0)
    elif kind == 'Area':
        deep = i >= 3
        cage(cr, W, H) if deep else axes(cr, W, H)
        x0, x1, y0 = 8, W - (16 if deep else 8), H - 8
        a, b = (32, 24, 30, 20), (16, 26, 12, 24)
        if i % 3 == 1:
            b = (18, 12, 16, 9)
        if i % 3 == 2:
            b = (12,) * 4
        xs = [x0 + (x1 - x0) * k / 3 for k in range(4)]
        if i == 3:
            poly(cr, [(xs[0] + 7, y0 - 7)] + [(x + 7, y - 2) for x, y in zip(xs, b)] + [(xs[-1] + 7, y0 - 7)], B)
            poly(cr, [(xs[0], y0)] + list(zip(xs, a)) + [(xs[-1], y0)], A)
            return
        if deep:
            for ys, lo, c in ((b, a, B), (a, (y0,) * 4, A)):
                poly(cr, [(xs[3], ys[3]), (xs[3] + 6, ys[3] - 6), (xs[3] + 6, lo[3] - 6), (xs[3], lo[3])], dark(c))
            poly(cr, list(zip(xs, b)) + [(x + 6, y - 6) for x, y in list(zip(xs, b))[::-1]], dark(B, .85))
        poly(cr, [(xs[0], y0)] + list(zip(xs, b)) + [(xs[-1], y0)], B)
        poly(cr, [(xs[0], y0)] + list(zip(xs, a)) + [(xs[-1], y0)], A)
    elif kind == 'Doughnut':
        cr.set_antialias(cairo.ANTIALIAS_GRAY)
        slices(cr, 33, 30, 23 if not i else 21, [(30, A), (38, B), (32, C)], 3 if i else 0, hole=14)
        slices(cr, 33, 30, 13, [(26, A), (30, B), (44, C)], hole=6)
    elif kind == 'Radar':
        for k in (1, .66, .33):
            star(cr, 33, 32, 25 * k, (1,) * 5, (128, 128, 128))
        for n in range(5):
            path(cr, [(33, 32), (int(33 + 25 * math.cos(-math.pi / 2 + 2 * math.pi * n / 5)), int(32 + 25 * math.sin(-math.pi / 2 + 2 * math.pi * n / 5)))], (128, 128, 128))
        star(cr, 33, 32, 25, (.8, .5, .7, .4, .7), A if i == 2 else NAVY, i == 1, i == 2)
        star(cr, 33, 32, 25, (.4, .7, .3, .6, .3), B if i == 2 else PINK, i == 1, i == 2)
    elif kind == 'Surface':
        g = (128, 128, 128)
        if i < 2:
            cage(cr, W, H)
            net = [[(10 + 11 * a + 5 * b, 44 - 5 * b - (0, 14, 24, 10, 4)[a] - (0, 3, -6)[b]) for a in range(5)] for b in range(3)]
        else:
            net = [[(10 + 11 * a, 10 + 20 * b + (0, 5, -4, 6, 0)[a]) for a in range(5)] for b in range(3)]
        for b in (1, 0):
            for a in range(4):
                q = [net[b][a], net[b][a + 1], net[b + 1][a + 1], net[b + 1][a]]
                poly(cr, q, WINDOW if i % 2 else (A, B, C, D)[(a + b) % 4], g)
    elif kind == 'Bubble':
        axes(cr, W, H)
        cr.set_antialias(cairo.ANTIALIAS_GRAY)
        for x, y, r, c in ((19, 38, 7, A), (32, 20, 9, B), (50, 26, 6, A), (45, 43, 4, B)):
            cr.arc(x, y, r, 0, 2 * math.pi)
            if i:
                g = cairo.RadialGradient(x - r / 3, y - r / 3, 0, x, y, r)
                g.add_color_stop_rgb(0, 1, 1, 1); g.add_color_stop_rgb(1, *(v / 255 for v in c)); cr.set_source(g)
            else:
                rgb(cr, c)
            cr.fill_preserve(); rgb(cr, BLACK); cr.set_line_width(1); cr.stroke()
    elif kind == 'Stock':
        axes(cr, W, H)
        if i >= 2:
            path(cr, [(W - 7, 8), (W - 7, H - 7)], BLACK)
            for k, h in enumerate((14, 20, 10, 17)):
                brick(cr, 11 + 12 * k, H - 8, 8, h, A, 0)
        for k, (t, b, o, c) in enumerate(((12, 34, 28, 18), (9, 28, 14, 24), (16, 38, 34, 22), (10, 30, 24, 14))):
            x = 15 + 12 * k
            fill(cr, x, t, 1, b - t, BLACK)
            if i % 2:
                poly(cr, [(x - 2, min(o, c)), (x + 3, min(o, c)), (x + 3, max(o, c)), (x - 2, max(o, c))], WINDOW if c < o else BLACK)
            else:
                fill(cr, x, c, 4, 1, BLACK)


def icon(kind):
    """the little sign before the name of a type"""
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 16, 16)
    cr = cairo.Context(s)
    cr.set_antialias(cairo.ANTIALIAS_NONE)
    red, blue, gold = (128, 0, 0), (0, 0, 255), (255, 204, 0)

    def ax():
        fill(cr, 1, 1, 1, 14, BLACK); fill(cr, 1, 14, 14, 1, BLACK)
    if kind == 'Column':
        ax()
        for x, h, c in ((3, 6, blue), (6, 11, NAVY), (9, 8, blue), (12, 4, NAVY)):
            fill(cr, x, 14 - h, 2, h, c)
    elif kind == 'Bar':
        for y, w in ((2, 7), (5, 11), (8, 14), (11, 9)):
            fill(cr, 1, y, w, 2, BLACK)
        fill(cr, 1, 1, 1, 14, BLACK)
    elif kind == 'Line':
        ax(); path(cr, [(2, 11), (5, 5), (9, 9), (14, 3)], red); path(cr, [(2, 6), (6, 9), (10, 4), (14, 8)], blue)
    elif kind == 'XY (Scatter)':
        ax(); dots(cr, [(4, 11), (6, 6), (9, 9), (12, 4), (13, 10)], blue, 1); dots(cr, [(4, 4), (8, 5), (10, 12)], red, 1)
    elif kind == 'Area':
        ax(); poly(cr, [(2, 13), (2, 8), (6, 4), (10, 8), (14, 5), (14, 13)], red, None); poly(cr, [(2, 13), (2, 11), (7, 8), (14, 12), (14, 13)], blue, None)
    elif kind in ('Pie', 'Doughnut'):
        cr.set_antialias(cairo.ANTIALIAS_GRAY); cr.set_line_width(1)
        slices(cr, 8, 8, 6, [(30, blue), (30, red), (40, gold)] if kind == 'Pie' else [(50, NAVY), (25, red), (25, blue)], hole=0 if kind == 'Pie' else 2.5)
    elif kind == 'Radar':
        star(cr, 8, 8, 7, (1,) * 5, BLACK); star(cr, 8, 8, 7, (.4, .7, .4, .6, .7), red); star(cr, 8, 8, 7, (.8, .3, .6, .3, .4), blue)
    elif kind == 'Surface':
        poly(cr, [(1, 11), (6, 4), (15, 4), (11, 11)], blue); poly(cr, [(1, 14), (4, 9), (15, 8), (11, 14)], gold)
    elif kind == 'Bubble':
        cr.set_antialias(cairo.ANTIALIAS_GRAY)
        for x, y, r, c in ((5, 5, 3, red), (11, 9, 3.5, blue), (4, 12, 2, blue)):
            cr.arc(x, y, r, 0, 7); rgb(cr, c); cr.fill()
    elif kind == 'Stock':
        ax()
        for x, t, h in ((4, 3, 8), (7, 5, 7), (10, 2, 8), (13, 4, 7)):
            fill(cr, x, t, 1, h, (0, 128, 128)); fill(cr, x, t + 3, 2, 1, BLACK)
    elif kind == 'Cylinder':
        for x, h in ((2, 7), (6, 11), (10, 8)):
            fill(cr, x, 14 - h, 4, h, NAVY); fill(cr, x + 1, 14 - h, 1, h, blue); fill(cr, x, 13 - h, 4, 1, A)
    else:
        for x, h, c in ((1, 8, blue), (5, 12, red), (9, 9, NAVY)):
            poly(cr, [(x, 14), (x + 3, 14 - h), (x + 6, 14)], c, None)
    s.flush()
    return Gdk.pixbuf_get_from_surface(s, 0, 0, 16, 16)


class Tiles(Gtk.DrawingArea):
    """the sub-types; the chosen one has its colours turned around"""
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.set_can_focus(True)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.connect('draw', self.draw)
        self.connect('button-press-event', self.press)
        self.connect('key-press-event', self.key)
        self.connect('focus-in-event', lambda *_: self.queue_draw())
        self.connect('focus-out-event', lambda *_: self.queue_draw())

    def places(self):
        k = self.win.v['type']
        n = len(SAYS[k])
        if k == 'XY (Scatter)':
            return [(0, 0), (0, 1), (1, 1), (0, 2), (1, 2)]
        return [(i % 3, i // 3) for i in range(n)]

    def draw(self, _w, cr):
        v = self.win.v
        for i, (c, r) in enumerate(self.places()):
            x, y = 69 * c, 63 * r
            fill(cr, x, y, 67, 61, WINDOW)
            edge(cr, x, y, 67, 61, 'sunken')
            cr.save(); cr.rectangle(x + 2, y + 2, 63, 57); cr.clip(); cr.translate(x, y)
            cr.push_group()
            fill(cr, 0, 0, 67, 61, WINDOW if (v['type'], i) not in MISSING else FACE)
            tile(cr, v['type'], i)
            if i == v['sub'] and not v.get('custom'):
                cr.set_operator(cairo.OPERATOR_DIFFERENCE); cr.set_source_rgb(1, 1, 1); cr.paint()
            cr.pop_group_to_source()
            cr.paint_with_alpha(.35 if (v['type'], i) in MISSING else 1)
            cr.restore()
            if i == v['sub'] and self.has_focus() and self.win.get_focus_visible():
                cr.set_antialias(cairo.ANTIALIAS_NONE); rgb(cr, HILIGHT); cr.set_line_width(1); cr.set_dash([1, 1]); cr.rectangle(x + 4.5, y + 4.5, 57, 51); cr.stroke(); cr.set_dash([])

    def press(self, _w, ev):
        self.grab_focus()
        for i, (c, r) in enumerate(self.places()):
            if 0 <= ev.x - 69 * c < 67 and 0 <= ev.y - 63 * r < 61:
                self.win.sub(i)
                if ev.type == Gdk.EventType._2BUTTON_PRESS:
                    self.win.press_next() if '!next' in self.win.w else self.win.on_ok()
        return True

    def key(self, _w, ev):
        d = {Gdk.KEY_Left: (-1, 0), Gdk.KEY_Right: (1, 0), Gdk.KEY_Up: (0, -1), Gdk.KEY_Down: (0, 1)}.get(ev.keyval)
        if d is None:
            return False
        p = self.places()
        c, r = p[self.win.v['sub']]
        if (c + d[0], r + d[1]) in p:
            self.win.sub(p.index((c + d[0], r + d[1])))
        return True


class ChartWizard(XBox):
    alone = 0                                               # the page by itself, as the box of an opened chart
    title = 'Chart Wizard - Step 1 of 4 - Chart Type'
    NAMES = ('Chart Type', 'Chart Source Data', 'Chart Options', 'Chart Location')
    SIZES = ((396, 308), (394, 358), (453, 221), (440, 163))

    def before(self):
        self.v = self.data['v']
        self.step_, self.wait, self.pic, self.series_at, self.sample, self.front = self.alone or 1, 0, None, 0, False, None
        self.options = self.data.get('options') or {}
        self.show_picture(self.data.get('picture'))

    # -- the pages
    def content(self):
        s = self.step_
        if not self.alone:
            self.title = 'Chart Wizard - Step %d of 4 - %s' % (s, self.NAMES[s - 1])
        self.set_title(self.title)
        self.W, self.H = self.SIZES[s - 1]
        self.bottom = None
        return getattr(self, 'page_%d' % s)()

    def page_1(self):
        self.old = {'from': 'b'}
        return {'Standard Types': [text(5, 15, '&Chart type:'), lst('#kind', 6, 25, 158, 190), text(177, 15, 'Chart sub-&type:'), area('#tiles', 178, 25, 207, 189), area('#says', 177, 224, 209, 51),
                                   btn('!hold', 177, 294, 209, 'Press and hold to &view sample')],
                'Custom Types': [text(5, 15, '&Chart type:'), lst('#custom', 6, 25, 158, 205), text(177, 15, 'Sample:'), area('#chart', 177, 25, 209, 150), area('#says2', 177, 184, 209, 46),
                                 text(5, 250, 'Select from'), radio('', 14, 270, '&User-defined', 'u'), radio('from', 14, 288, '&Built-in', 'b', same=True)]}

    def page_2(self):
        v, kind = self.v, self.v['points']
        ser = v['series']
        self.series_at = min(self.series_at, len(ser) - 1)
        s = ser[self.series_at] if ser else {'name': '', 'values': ''}
        self.old = {'range': v['range'], 'in': 'rows' if v['rows'] else 'columns', 'name': s.get('name', ''), 'values': s.get('values', '')}
        if kind:
            self.old['x'] = s.get('x', '')
            if kind == 'bubble':
                self.old['size'] = s.get('size', '')
        else:
            self.old['cats'] = v['cats']
        see = area('#chart', 30, 9, 331, 167)
        f = lambda y, t, key: [text(146, y + 1, t)] + ref(key, 209, y, 170, how='full')
        page = [see, area('#line', 8, 187, 378, 2), text(10, 198, '&Series'), lst('#series', 10, 206, 123, 70), btn('!add', 10, 290, 60, '&Add'), btn('!remove', 73, 290, 60, '&Remove')]
        if kind == 'xy':
            page += f(205, '&Name:', 'name') + f(233, '&X Values:', 'x') + f(261, '&Y Values:', 'values')
        elif kind:
            page += f(202, '&Name:', 'name') + f(226, '&X Values:', 'x') + f(250, '&Y Values:', 'values') + f(274, 'Si&zes:', 'size')
        else:
            page += f(216, '&Name:', 'name') + f(266, '&Values:', 'values') + [area('#line2', 8, 307, 378, 2), text(9, 327, 'Ca&tegory (X) axis labels:')] + ref('cats', 180, 326, 199, how='full')
        return {'Data Range': [see[:1] + ('#chart1',) + see[2:], area('#line3', 8, 187, 378, 2), text(11, 208, '&Data range:')] + ref('range', 89, 208, 291, how='full') + [
            text(11, 238, 'Series in:'), radio('in', 95, 239, '&Rows', 'rows'), radio('in', 95, 258, 'Co&lumns', 'columns', same=True)], 'Series': page}

    def page_3(self):
        self.old = dict(self.options)
        return ChartOptions.content(self)

    def page_4(self):
        self.old = {'where': self.v['where'], 'new': self.v['new'], 'sheet': self.v['sheet']}
        return [box('', 6, 9, 428, 114, 'Place chart:'), area('#new', 27, 30, 41, 33), radio('where', 84, 46, 'As new &sheet:', 'new'), edit('new', 192, 46, 236),
                area('#in', 27, 82, 41, 33), radio('where', 84, 98, 'As &object in:', 'in', same=True), combo('sheet', 192, 98, 236, [(x, x) for x in self.data['sheets']]),
                area('#help', 9, 135, 25, 24), btn('!cancel', 122, 146, 74, 'Cancel'), btn('!back', 205, 146, 74, '< &Back'), btn('!next', 279, 146, 74, 'Next >'), btn('!ok', 361, 146, 74, '&Finish')]

    def buttons(self, gap):
        if self.alone:
            return super().buttons(gap)
        row = Gtk.Box()
        h = Assistant()
        h.set_size_request(25, 24)
        h.connect('clicked', lambda *_: say({'help': True}))
        c = Gtk.CssProvider()                               # as narrow as in the box without tabs
        c.load_from_data(b'button { min-width: 0; padding-left: 0; padding-right: 0; }')
        h.get_style_context().add_provider(c, Gtk.STYLE_PROVIDER_PRIORITY_USER + 9)
        row.pack_start(h, False, False, 0)
        for key, t, right in (('ok', '&Finish', 0), ('next', 'Next >', 9), ('back', '< &Back', 0), ('cancel', 'Cancel', 9)):
            b = Gtk.Button.new_with_mnemonic(w2kdlg.mnemonic(t))
            b.set_size_request(75, 24)
            b.get_style_context().add_class('paneless-cpl2-sized')
            b.set_can_default(True)
            b.set_margin_end(right)
            b.connect('clicked', lambda _b, k=key: getattr(self, {'ok': 'on_ok'}.get(k, 'press_' + k))())
            row.pack_end(b, False, False, 0)
            self.w['!' + key] = b
        self.ok = self.w['!next']
        return row

    def area(self, key, o):
        if key == '#tiles':
            self.tiles = Tiles(self)
            return self.tiles
        if key == '#chart1':
            return super().area('#chart', o)
        return super().area(key, o)

    def draw_line(self, w, cr):
        fill(cr, 0, 0, w.get_allocated_width(), 1, SHADOW); fill(cr, 0, 1, w.get_allocated_width(), 1, HILIGHT)

    draw_line2 = draw_line3 = draw_line

    def draw_says(self, w, cr, t=None):
        W, H = w.get_allocated_width(), w.get_allocated_height()
        fill(cr, 0, 0, W, 1, SHADOW); fill(cr, 0, 0, 1, H, SHADOW); fill(cr, 0, H - 1, W, 1, HILIGHT); fill(cr, W - 1, 0, 1, H, HILIGHT)
        k = (self.v['type'], self.v['sub'])
        t = t or SAYS[k[0]][k[1]] if k not in MISSING or t else GONE
        lines(w, cr, t, 3, 3 if len(t) < 110 else 0, W - 6)

    def draw_says2(self, w, cr):
        self.draw_says(w, cr, CUSTOM.get(self.v['custom'] or '', ' '))

    draw_new, draw_in, show_picture = ChartLocation.draw_new, ChartLocation.draw_in, ChartOptions.show_picture

    def draw_chart(self, w, cr):
        if self.step_ == 3 or self.v['series'] and not self.v.get('bad'):
            ChartOptions.draw_chart(self, w, cr)
            return
        fill(cr, 0, 0, w.get_allocated_width(), w.get_allocated_height(), WINDOW)
        edge(cr, 0, 0, w.get_allocated_width(), w.get_allocated_height(), 'sunken')

    # -- life
    def made(self):
        s = self.step_
        if not self.alone:
            self.w['!back'].set_sensitive(s > 1)
            self.w['!next'].set_sensitive(s < 4)
        getattr(self, 'made_%d' % s)()

    def made_1(self):
        for key, names, now in (('#kind', KINDS, self.v['type']), ('#custom', list(CUSTOM), self.v['custom'])):
            tv = self.w[key]
            fill_list(tv, names, names.index(now) if now in names else 0, 17 if key == '#kind' else 13)
            if key == '#kind':
                m = Gtk.ListStore(GdkPixbuf.Pixbuf, str)
                for n in names:
                    m.append([icon(n), n])
                for c in tv.get_columns():
                    tv.remove_column(c)
                col, p, t = Gtk.TreeViewColumn(), Gtk.CellRendererPixbuf(), Gtk.CellRendererText()
                col.pack_start(p, False); col.pack_start(t, True)
                col.add_attribute(p, 'pixbuf', 0); col.add_attribute(t, 'text', 1)
                tv.append_column(col)
                rows(tv, 17)
                p.set_fixed_size(20, 17)
                tv.set_model(m)
                tv.set_cursor(Gtk.TreePath(names.index(now) if now in names else 0))
            tv.connect('row-activated', lambda *_: self.press_next() if '!next' in self.w else self.on_ok())
        if not self.v['custom']:
            self.w['#custom'].get_selection().unselect_all()
        self.w['#kind'].get_selection().connect('changed', lambda *_: self.typed('#kind'))
        self.w['#custom'].get_selection().connect('changed', lambda *_: self.typed('#custom'))
        h = self.w['!hold']
        h.connect('pressed', lambda *_: self.hold(True)); h.connect('released', lambda *_: self.hold(False))
        h.set_sensitive(self.may())
        self.may_go()
        if self.get_visible():
            self.get_child().show_all()                         # a page can only be chosen when it is there
        self.tabs.choose('Custom Types' if self.v['custom'] else 'Standard Types')

    def may(self):
        return bool(self.v['custom']) or (self.v['type'], self.v['sub']) not in MISSING

    def may_go(self):
        for k in ('!next', '!ok', '!hold'):
            if k in self.w:
                self.w[k].set_sensitive(self.may())
        if self.alone:
            self.ok.set_sensitive(self.may())

    def typed(self, key):
        i = picked(self.w[key])
        if i < 0 or not self.ready:
            return
        self.ready = False
        if key == '#kind':
            self.v.update(type=KINDS[i], custom=None, sub={'Column': 0, 'Line': 3}.get(KINDS[i], 0))
            self.w['#custom'].get_selection().unselect_all()
        else:
            self.v['custom'] = list(CUSTOM)[i]
            self.w['#kind'].get_selection().unselect_all()
        self.ready = True
        self.changed_type()

    def sub(self, i):
        self.v.update(sub=i, custom=None)
        self.changed_type()

    def changed_type(self):
        self.may_go()
        self.queue_draw()
        if self.may():
            self.look()

    def hold(self, on):
        """as long as the button is down, the chart stands in the place of the sub-types"""
        if on:
            w = self.front = Gtk.DrawingArea()
            w.connect('draw', lambda a, cr: ChartOptions.draw_chart(self, a, cr))
            self.tiles.get_parent().put(w, 178, 25)
            w.set_size_request(207, 189)
            self.tiles.hide(); w.show()
        elif self.front:
            self.front.destroy()
            self.front = None
            self.tiles.show()

    def made_2(self):
        self.names()
        l = self.w['#series']
        l.get_selection().connect('changed', lambda *_: self.pick_series())
        self.w['!add'].set_sensitive(True)
        self.w['!remove'].set_sensitive(bool(self.v['series']))
        self.changed(['range', 'in'], self.ranged)
        self.changed([k for k in ('name', 'values', 'x', 'size', 'cats') if k in self.w], self.edited)
        for k in ('name', 'values', 'x', 'size'):
            if k in self.w and not self.v['series']:
                self.on(k, False)

    def names(self):
        fill_list(self.w['#series'], [s.get('says') or 'Series%d' % (i + 1) for i, s in enumerate(self.v['series'])], self.series_at)

    def pick_series(self):
        i = picked(self.w['#series'])
        if not self.ready or i < 0 or i == self.series_at:
            return
        self.series_at = i
        self.ready = False
        for k in ('name', 'values', 'x', 'size'):
            if k in self.w:
                self.w[k].set_text(self.v['series'][i].get(k, ''))
        self.ready = True

    def ranged(self):
        """another range, or rows instead of columns: the series are made anew"""
        if self.ready:
            self.v['range'], self.v['rows'] = self.w['range'].get_text(), self.value('in') == 'rows'
            self.look('range')

    def edited(self):
        if not self.ready:
            return
        if 'cats' in self.w:
            self.v['cats'] = self.w['cats'].get_text()
        if self.v['series']:
            s = self.v['series'][self.series_at]
            for k in ('name', 'values', 'x', 'size'):
                if k in self.w:
                    s[k] = self.w[k].get_text()
        self.v['own'] = True
        self.look()

    def press_add(self):
        s = {'name': '', 'values': '={1}'}
        if self.v['points']:
            s['x'] = self.v['series'][0].get('x', '') if self.v['series'] else ''
            if self.v['points'] == 'bubble':
                s['size'] = ''
        s['values'] = ''
        self.v['series'].append(s)
        self.v['own'] = True
        self.series_at = len(self.v['series']) - 1
        self.again('name')

    def press_remove(self):
        if self.v['series']:
            del self.v['series'][self.series_at]
            self.v['own'] = True
            self.series_at = max(0, self.series_at - 1)
            self.again('!add')
            self.look()

    def again(self, focus=None, tab='Series'):
        self.together()
        self.tabs.choose(tab)
        self.get_child().show_all()
        if focus:
            self.w[focus].grab_focus()

    def made_3(self):
        keys = [k for k in self.kind if k and k[0] not in '#!']
        self.changed(keys, self.opted)
        ChartOptions.links(self)

    def opted(self):
        if not self.ready:
            return
        ChartOptions.links(self)
        self.options.update(self.collect())
        self.v['options'] = dict(self.options)
        self.look()

    def made_4(self):
        ChartLocation.made(self)
        self.w['!next'].set_sensitive(False)

    # -- Office draws the chart
    def look(self, what=''):
        self.asked_ = what or getattr(self, 'asked_', '')
        if self.wait:
            GLib.source_remove(self.wait)
        self.wait = GLib.timeout_add(300, self.ask_office)

    def ask_office(self):
        self.wait = 0
        what, self.asked_ = self.asked_, ''
        say({'ask': {'v': self.v, 'what': what}})
        return False

    def answer(self, m):
        same = m['series'] is None
        self.v['points'] = m['points']
        if not same:
            self.v.update(series=m['series'], cats=m['cats'], own=False)
        for s, t in zip(self.v['series'], m['says']):
            s['says'] = t
        self.v['bad'] = m['bad']
        self.show_picture(m['picture'])
        if m['options']:
            self.options = m['options']
        if self.step_ == 2:
            self.ready = False
            if not same:
                self.series_at = 0
                ser = self.v['series'][0] if self.v['series'] else {}
                for k in ('name', 'values', 'x', 'size', 'cats'):
                    if k in self.w:
                        self.w[k].set_text(self.v['cats'] if k == 'cats' else ser.get(k, ''))
                        self.on(k, bool(ser) or k == 'cats')
                self.w['!remove'].set_sensitive(bool(ser))
                if self.value('in') != ('rows' if self.v['rows'] else 'columns'):
                    self.show_value('in', 'rows' if self.v['rows'] else 'columns')
            self.names()
            self.ready = True
        self.queue_draw()
        if getattr(self, 'going', None):
            d, self.going = self.going, None
            self.turned(d)

    # -- the buttons
    def turn(self, d):
        if self.wait:                                       # what was changed last is asked for first
            GLib.source_remove(self.wait)
            self.wait = 0
            self.going = d
            self.ask_office()
            return
        if self.step_ == 1 and d > 0:                       # the pages after it depend on the type
            self.going = d
            self.asked_ = '' if self.v.get('own') else 'range'
            self.ask_office()
            return
        self.turned(d)

    def turned(self, d):
        self.leave()
        self.step_ += d
        self.together()
        self.get_child().show_all()
        self.resize(1, 1)
        GLib.idle_add(self.first)
        if self.step_ == 4:
            self.w['!ok'].grab_default(); self.w['!ok'].grab_focus()
        elif self.step_ == 2:
            self.w['range'].grab_focus()

    def leave(self):
        if self.step_ == 4:
            self.v.update(self.collect())

    def press_next(self):
        if self.step_ < 4 and self.w['!next'].get_sensitive():
            self.turn(1)

    def press_back(self):
        if self.step_ > 1:
            self.turn(-1)

    def press_cancel(self):
        self.destroy()

    def good(self, v):
        self.leave()
        if self.step_ == 4 and not ChartLocation.good(self, v):
            return False
        if self.step_ == 4:
            self.v.update(v)
        v.clear()
        v.update({k: x for k, x in self.v.items() if k != 'bad'})
        return True

    def refused(self, t):
        key = t.get('key')
        self.wrong(key, t['text']) if key in self.w else super().refused(dict(t, key=None))


class ChartType(ChartWizard):
    alone, title = 1, 'Chart Type'


class SourceData(ChartWizard):
    alone, title = 2, 'Source Data'


BOXES = {'Excel.' + c.__name__: c for c in (ChartWizard, ChartType, SourceData)}
