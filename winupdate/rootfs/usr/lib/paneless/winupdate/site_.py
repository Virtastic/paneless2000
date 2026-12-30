# PANELESS Windows Update - the frames of the version 4 site: header, left pane, footer (sizes from its
# own style sheets, checked against refs/mit-wu4-checking_updates.jpg).
from page import *


class Header(Canvas):
    """80 px: banner, black menu tab, Microsoft wordmark, navigation row."""
    MENU = (('All Products', 'arp', 'Go to Add/Remove Programs.'), ('Support', 'support', 'Learn how to get help.'), ('Search', 'search', 'Search for files, folders and computers.'),
            ('microsoft.com Guide', 'help', 'Open Windows 2000 Help.'))
    NAV = (('Home', 'welcome', 'Go to the Windows Update welcome page.'), ('Windows Catalog', 'arp', 'Find programs to add to this computer.'), ('Windows Family', 'winver', 'About Windows 2000.'),
           ('Office Update', 'office', 'See the updates for Microsoft Office.'), ('Windows Update Worldwide', 'intl', 'Choose your region and language.'))

    def __init__(self, go, status):
        super().__init__(BANNER, status); self.set_size_request(-1, 80)
        kw = dict(font=VERDANA, colour='#ffffff', linkcolour='#ffffff', hot='#aeb2fe', underline=False, nowrap=True)

        def row(items, bold):
            runs = []
            for t, c, tip in items:
                if runs:
                    runs.append('  |  ' if bold else ' | ')       # the bars are never bold on the site: only the links are
                runs.append(A(t, lambda c=c: go(c), tip, bold=bold))
            return Text(*runs, **kw)
        self.menu, self.nav = row(self.MENU, False), row(self.NAV, True)
        self.set(HeaderBlock(self.menu, self.nav))


class HeaderBlock(Block):
    def __init__(self, menu, nav):
        self.menu, self.nav = menu, nav

    def layout(self, cv, w):
        self.w, self.h = w, 80
        self.menu.layout(cv, w); self.nav.layout(cv, w)
        return 80

    def draw(self, cv, cr, x, y):
        k = cv.get_scale_factor(); w = self.w
        paint(cr, image('banner', k)[0], 0, 0)
        mx = w - 12 - self.menu.tw - 6      # black tab: 20 px, with the 17 px curve on its left
        fill(cr, mx, 0, w - mx, 20, BLACK)
        cr.move_to(mx - 17, 0); cr.curve_to(mx - 8, 0, mx, 6, mx, 17); cr.line_to(mx, 20); cr.line_to(mx + 1, 20); cr.line_to(mx + 1, 0); cr.close_path(); cr.set_source_rgb(0, 0, 0); cr.fill()
        self.menu.draw(cv, cr, mx + 6, (20 - self.menu.h) // 2)
        ms, mw, _ = image('ms', k); paint(cr, ms, w - 20 - mw, 30)
        self.nav.draw(cv, cr, 15, 60 + (19 - self.nav.h) // 2)
        fill(cr, 0, 79, w, 1, WHITE)

    def targets(self, x, y):
        yield from self.menu.targets(self.w - 12 - self.menu.tw, (20 - self.menu.h) // 2)
        yield from self.nav.targets(15, 60 + (19 - self.nav.h) // 2)


class Footer(Canvas):
    def __init__(self, go, status):
        super().__init__(BANNER, status); self.set_size_request(-1, 24)
        kw = dict(font=VERDANA, colour='#ffffff', linkcolour='#ffffff', hot='#aeb2fe', underline=True, nowrap=True)
        t = Text('\u00a9 2003 Microsoft Corporation. All rights reserved.\u00a0\u00a0 ', A('Terms of use.', lambda: go('about')), '\u00a0\u00a0 ', A('Accessibility.', lambda: go('access')), **kw)
        self.set(V(H((t, None, 'm'), pad=(0, 7, 0, 7), minh=23), border=(1, 0, 0, 0), bc=WHITE))


class Item(Block):
    """A line of the left pane: 11 px bullet and label; selected, disabled (greyed) and hover states."""
    def __init__(self, text, cb, tip, enabled=True, selected=False, sub=False, expanded=None):
        self.a = A(text, cb, tip, enabled); self.selected, self.expanded = selected, expanded
        self.t = Text(self.a); self.ind = 16 if sub else 0

    def layout(self, cv, w):
        self.w = w; self.t.layout(cv, w - 21 - 5 - self.ind); self.h = max(21, self.t.h + 8)
        return self.h

    def draw(self, cv, cr, x, y):
        if self.selected:
            fill(cr, x + self.ind, y, self.w - self.ind, self.h, TOCSEL)
        bullet(cr, x + self.ind + 4, y + 5, 1.0 if self.a.enabled else 0.4, self.expanded)
        self.t.draw(cv, cr, x + self.ind + 21, y + 4)

    def targets(self, x, y):
        if self.a.enabled:
            yield (x + self.ind, y, self.w - self.ind, self.h), self.a, self.t


def bullet(cr, x, y, alpha=1.0, minus=None):
    """the 11x11 box: black frame, light grey shading, a dot (or a minus when open)"""
    cr.push_group()
    fill(cr, x, y, 11, 11, rgb('161616'))
    for i in range(9):
        for j in range(9):
            v = 1.0 - 0.16 * (i + j) / 16.0
            cr.set_source_rgb(v, v, v); cr.rectangle(x + 1 + i, y + 1 + j, 1, 1); cr.fill()
    fill(cr, x + 5, y + 5, 1, 1, BLACK) if not minus else fill(cr, x + 3, y + 5, 5, 1, BLACK)
    cr.pop_group_to_source(); cr.paint_with_alpha(alpha)


class Toc(Canvas):
    """250 px left frame: framed box inside an 11 px margin, 3 px blue line at the right."""
    W = 250

    def __init__(self, status):
        super().__init__(TOCBG, status); self.set_size_request(self.W, -1)
        self.connect('size-allocate', lambda *a: None)

    def show(self, rows):
        """rows: Item or a sub header string"""
        kids = []
        for r in rows:
            kids.append(V(Text(r, bold=True, colour=SUBHEAD), pad=(18, 0, 4, 4)) if isinstance(r, str) else r)
        head = V(Text('Windows Update', bold=True, colour='#ffffff'), pad=(5, 11, 5, 11), bg=BOXHEAD)
        self.box = V(head, V(*kids, pad=(11, 11, 11, 11)), bg=BOXBODY, border=(1, 1, 1, 1), bc=BOXEDGE)
        self.set(TocBlock(self.box), top=False)


class TocBlock(Block):
    def __init__(self, box):
        self.box = box

    def layout(self, cv, w):
        self.w = w; ah = cv.get_allocation().height; self.box.minh = max(0, ah - 23)
        self.h = max(ah, self.box.layout(cv, w - 3 - 22) + 23)
        return self.h

    def draw(self, cv, cr, x, y):
        self.box.draw(cv, cr, x + 11, y + 11)
        fill(cr, x + self.w - 3, 0, 3, cv.get_allocation().height, TOCEDGE)

    def targets(self, x, y):
        yield from self.box.targets(x + 11, y + 11)
