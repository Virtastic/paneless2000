"""Excel 2000's Sort, Sort Warning and Sort Options.  Written by us after pictures of the original windows; started through boxes.py."""
import sys

from boxes import Box, Inner, Gtk, group, btn, text, check, radio, combo

NONE = -1


class Sort(Box):
    title, W, H = 'Sort', 267, 257

    def __init__(self, data, xid, keys):
        self.which = 'chosen'
        if data['warn']:
            got = SortWarning.open_first(data, xid, keys)
            if got is None:
                sys.exit(0)                                 # cancelled: Office hears nothing
            self.which = got['do']
        self.r = data['ranges'][self.which]
        b = self.r['before'] or {'keys': [[0, True]], 'header': self.r['header'], 'case': False, 'list': NONE, 'across': False}
        self.more = {'case': b['case'], 'list': b['list'], 'across': b['across']}
        v = {'head': bool(b['header'])}
        n = len(self.r['rows'] if b['across'] else self.r['columns'])
        for i in range(3):
            at, up = b['keys'][i] if i < len(b['keys']) and b['keys'][i][0] < n else (0 if i == 0 else NONE, True)
            v['by%d' % i], v['up%d' % i] = at, up
        self.start = v
        super().__init__(dict(data, values=v), xid, keys)

    def content(self):
        o, up = [], (('A&scending', 'D&escending'), ('As&cending', 'Desce&nding'), ('Ascend&ing', 'Descendin&g'))
        up = (('&Ascending', '&Descending'),) + up[1:]
        for i, y in enumerate((0, 55, 110)):
            o += [group(15 + y + (i == 2), 'Then by' if i else 'Sort by', 5, 256), combo('by%d' % i, 14, 38 + y, 118, self.names(i)),
                  radio('up%d' % i, 151, 34 + y, up[i][0], True), radio('up%d' % i, 151, 52 + y, up[i][1], False, same=True)]
        return o + [group(181, 'My list has', 5, 256), radio('head', 15, 203, 'Header &row', True), radio('head', 117, 203, 'No header ro&w', False),
                    btn('!options', 7, 239, 71, '&Options...'), btn('!ok', 112, 239, 71, 'OK'), btn('!cancel', 190, 239, 71, 'Cancel')]

    def names(self, i, head=None):
        r = self.r
        t = r['rows'] if self.more['across'] else r['heads'] if (self.start['head'] if head is None else head) else r['columns']
        return ([(NONE, '(none)')] if i else []) + list(enumerate(t))

    def made(self):
        self.changed(['head'], self.rename)
        self.greyed()

    def greyed(self):
        self.on('head', not self.more['across'])

    def rename(self):
        for i in range(3):
            key, w = 'by%d' % i, self.w['by%d' % i]
            now, items = self.value(key), self.names(i, self.value('head'))
            if now not in [v for v, _ in items]:
                now = items[0][0]
            w.remove_all()
            for _v, t in items:
                w.append_text(t)
            w._values = [v for v, _ in items]
            self.show_value(key, now)

    def press_options(self):
        got = SortOptions.open(self, {'values': dict(self.more), 'lists': self.data['lists']})
        if got is not None:
            self.more = {k: got[k] for k in self.more}
            self.greyed()
            self.rename()

    def good(self, v):
        by = [(v['by%d' % i], v['up%d' % i]) for i in range(3)]
        keys = []
        for at, up in by:
            if at not in (NONE, None) and at not in [k for k, _ in keys]:
                keys.append([at, up])
        head = v['head']
        v.clear()
        v.update(self.more, keys=keys, header=head, range=self.which)
        return True


class SortWarning(Inner):
    title, W, H = 'Sort Warning', 357, 153

    @classmethod
    def open_first(cls, data, xid, keys):
        """before the box itself is there"""
        w = cls({'app': data['app'], 'values': {'do': 'region'}}, xid, keys)
        w.show_all()
        Gtk.main()
        return w.result

    def content(self):
        return [text(9, 16, 'Microsoft Excel found data next to your selection.  Since you have not'), text(9, 29, 'selected this data, it will not be sorted.'),
                text(9, 53, 'What do you want to do?'), radio('do', 18, 74, '&Expand the selection', 'region'), radio('do', 18, 93, '&Continue with the current selection', 'chosen', same=True),
                btn('!ok', 98, 130, 75, '&Sort...'), btn('!cancel', 183, 130, 75, 'Cancel')]


class SortOptions(Inner):
    title, W, H = 'Sort Options', 287, 140

    def content(self):
        lists = [(NONE, 'Normal')] + list(enumerate(self.data['lists']))
        return [text(5, 15, '&First key sort order'), combo('list', 5, 35, 183, lists), check('case', 5, 66, '&Case sensitive'),
                group(90, 'Orientation', 5, 185), radio('across', 14, 108, 'Sort &top to bottom', False), radio('across', 14, 126, 'Sort &left to right', True, same=True),
                btn('!ok', 206, 35, 74, 'OK'), btn('!cancel', 206, 65, 74, 'Cancel')]
