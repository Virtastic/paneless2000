"""Dial-up connections: a modem calls an Internet provider or an office (rasdlg.dll dialogs 115, 119, 1421, 155, 156, 167, 102, 107, 168).

NetworkManager keeps the connection and its password and sets addresses and name servers; /usr/lib/paneless/dialup/paneless-dialup, which it starts,
has the modem dial and runs pppd.  Here: the wizard's page, the Connect window with number and location, the progress and the errors, the Properties.
The number goes through the dialing rules of Phone and Modem Options (tapi.py) at the moment of the click and reaches the program as a secret of this
one call: it is stored nowhere, and nothing dials without this window."""
import json
import os
import re

from cplbase import Gtk, Gdk, GLib, dry_spawn, message, surface, fill, SHADOW, TEXT, WINDOW
import netconns as nc
import tapi
import tapirules
import w2kdlg
from dialer import (CANCEL, DIAL, HELP, PASSWORD, PICTURE, PROPERTIES, SAVE, SAVED, USER, Dialer, Log, default_button, option, put_option, window)
from w2kdlg import DlgPage, S, add_page, dialog, mnemonic

ICON = 'paneless-conn-modem'

V = GLib.Variant
SAID = '/run/paneless-dialup/said'
PHONE, PLACE, RULES = 1416, 1414, 1108
# mprmsg.dll, for what a modem can say; the texts that the tree has already stay
for _n, _t in ((629, 'The connection was closed by the remote computer.'), (630, 'The modem (or other connecting device) was disconnected due to hardware failure.'),
               (633, 'The modem (or other connecting device) is already in use or is not configured properly.'),
               (651, 'The modem (or other connecting device) has reported an error.'), (676, 'The phone line is busy.'), (680, 'There was no dial tone.'),
               (797, 'The connection failed because the modem (or other connecting device) was not found. Please make sure that the modem or other '
                     'connecting device is installed.')):
    w2kdlg.strings('mprmsg').setdefault(_n, _t)
WHY = {'MODEM busy': 676, 'MODEM noanswer': 678, 'MODEM nocarrier': 678, 'MODEM nodialtone': 680, 'MODEM error': 651, 'MODEM used': 633, 'MODEM gone': 797,
       'PPP 19': 691, 'PPP 16': 629, 'PPP 15': 721, 'PPP 10': 733}
IDLE = ((0, 489, 'never'), (60, 477, '1 minute'), (300, 486, '5 minutes'), (600, 474, '10 minutes'), (1800, 481, '30 minutes'), (3600, 476, '1 hour'),
        (7200, 479, '2 hours'), (14400, 484, '4 hours'), (28800, 488, '8 hours'), (86400, 478, '24 hours'))


def ready():
    """can this computer dial? the program is there and a modem is plugged in"""
    return nc.DIALUP in nc.plugins() and any(m['dev'] for m in tapi.modems())


# ------------------------------------------------------------------------------------------------ numbers
def number(area='', num='', country=1, rules=False, comment=''):
    return {'area': area, 'number': num, 'country': country, 'rules': rules, 'comment': comment}


def numbers(c):
    """the connection's numbers, the first one is dialled first"""
    try:
        got = [number(str(x['area']), str(x['number']), int(x['country']), bool(x['rules']), str(x.get('comment', ''))) for x in json.loads(c.data['numbers'])]
    except (KeyError, ValueError, TypeError):
        got = []
    return got or [number()]


def as_text(n):
    return tapi.canonical(tapi.country(n['country']).code, n['area'], n['number']) if n['rules'] else n['number']


def as_dialed(n, loc=None, cards=None):
    if n['rules'] and loc:
        return tapi.translate((tapi.country(n['country']).code, n['area'], n['number']), loc, cards)
    d = tapi.dialable(n['number'])
    return tapi.Dialed(d if d[:1] in ('T', 'P') else ('P' if loc and not loc['tone'] else 'T') + d if tapi.digits(d) else '', n['number'].strip())


def profile(name, uuid, m, n, everyone):
    """a new connection, as the original makes it: any logon the other side wants, no encryption asked for"""
    data = {'modem': m['id'], 'modem-name': m['name'], 'numbers': json.dumps([n]), 'password-flags': str(nc.NOT_SAVED), 'dial-flags': str(nc.NOT_SAVED), 'user': ''}
    return {'connection': nc._base(name, uuid, 'vpn', everyone), 'vpn': {'service-type': V('s', nc.DIALUP), 'timeout': V('u', 200), 'data': V('a{ss}', {k: v for k, v in data.items() if v})},
            'ipv4': {'method': V('s', 'auto')}, 'ipv6': {'method': V('s', 'disabled')}}


class NumberFields:
    """area code, number, country and "Use dialing rules", the same on a dialog of rasdlg.dll and on the wizard's page"""

    def __init__(self, area, num, country, rules, labels, n):
        self.area, self.num, self.country, self.rules, self.labels = area, num, country, rules, labels
        rules.connect('toggled', self.look)
        self.set(n)

    def set(self, n):
        self.area.get_child().set_text(n['area'])
        self.num.set_text(n['number'])
        self.country.set_active_id(str(tapi.country(n['country']).id))
        self.rules.set_active(n['rules'])
        self.look()

    def look(self, *_):
        for w in [self.area, self.country] + self.labels:
            w.set_sensitive(self.rules.get_active())

    def get(self, comment=''):
        return number(tapi.digits(self.area.get_child().get_text())[:8], re.sub(r'[\x00-\x1f\x7f]', '', self.num.get_text()).strip()[:80],
                      int(self.country.get_active_id() or 1), self.rules.get_active(), comment)


def page_fields(p, area, num, country, rules, labels, n):
    loc = tapi.current()
    p.combo(country, [(c.id, c.name) for c in tapi.countries()])
    p.combo(area, sorted({x['area'] for x in tapi.load()['locations'] if x['area']}))
    f = NumberFields(p.w[area], p.w[num], p.w[country], p.w[rules], [p.w[i] for i in labels], n)
    if not n['number'] and not n['rules'] and loc:
        f.country.set_active_id(str(loc['country']))
    return f


# ------------------------------------------------------------------------------------------------ Network Connection Wizard
def wizard_page(wiz, text):
    """'Phone Number to Dial' (168)"""
    p = wiz.interior('phone', S('rasdlg', 349, 'Phone Number to Dial'),
                     S('rasdlg', 348, 'You must specify the phone number of the computer or network you want to connect to.'))
    p.at(text('Type the phone number of the computer or network you are connecting to. If you want your computer to determine automatically how to dial '
              'from different locations, check Use dialing rules.'), 43, 71, 410)
    loc = tapi.current()
    area, num, country = Gtk.ComboBoxText.new_with_entry(), Gtk.Entry(activates_default=True, max_length=80), Gtk.ComboBoxText()
    area.get_child().set_width_chars(4)
    rules = Gtk.CheckButton.new_with_mnemonic('_Use dialing rules')
    labels = []
    for t, w, x, y, wide in (('_Area code:', area, 58, 137, 106), ('_Phone number:', num, 174, 137, 211), ('_Country/region code:', country, 58, 188, 327)):
        lab = Gtk.Label.new_with_mnemonic(t)
        p.at(lab, x, y)
        p.at(w, x, y + 16, wide, 21)
        lab.set_mnemonic_widget(w)
        labels.append(lab)
    for c in tapi.countries():
        country.append(str(c.id), c.name)
    for a in sorted({x['area'] for x in tapi.load()['locations'] if x['area']}):
        area.append_text(a)
    p.at(rules, 58, 238)
    wiz.dial = NumberFields(area, num, country, rules, [labels[0], labels[2]], number(country=loc['country'] if loc else tapi.home_country()))
    wiz.dial.num.connect('changed', wiz.update)
    modems = [m for m in tapi.modems() if m['dev']]
    wiz.modem = Gtk.ComboBoxText()
    for m in modems:
        wiz.modem.append(m['id'], '%s (%s)' % (m['name'], m['com']))
    wiz.modem.set_active(0)
    if len(modems) > 1:
        lab = Gtk.Label.new_with_mnemonic('_Select a device:')
        p.at(lab, 58, 266)
        p.at(wiz.modem, 174, 262, 211, 21)
        lab.set_mnemonic_widget(wiz.modem)
    return p


def wizard_ready(wiz):
    return bool(tapi.digits(wiz.dial.num.get_text()))


def wizard_profile(wiz, name, uuid, everyone):
    m = tapi.modem(wiz.modem.get_active_id()) or {'id': wiz.modem.get_active_id() or '', 'name': 'Modem'}
    return profile(name, uuid, m, wiz.dial.get(), everyone)


# ------------------------------------------------------------------------------------------------ Connect
class DialupDialer(Dialer):
    way, heard, through = '', False, False

    def __init__(self, nm, c):
        super().__init__(nm, c)
        self.calls, self.at, self.poll, self.seen = [], 0, 0, 0

    def begin(self):
        self.asks_number = option(self.c.uuid, 'number', True)
        self.ruled = any(n['rules'] for n in numbers(self.c))
        if self.ruled and tapirules.ensure_location(None) is None:
            GLib.idle_add(self.quit)
            return
        self.work_out()
        login = option(self.c.uuid, 'prompt', True) or not (self.save and self.c.user)
        if login or self.asks_number:
            self.ask(login)
        else:
            self.start()

    def work_out(self):
        data = tapi.load()
        self.calls = [as_dialed(n, tapi.current(data), data['cards']) for n in numbers(self.c)]
        self.at = 0

    def ask(self, login=True):
        c, rules = self.c, self.ruled
        n = (1421 if rules else 119) if login and self.asks_number else 116 if login else 115

        def picture(_c):
            a, art = Gtk.DrawingArea(), surface('rasdlg-100')

            def draw(_w, cr):                                      # SS_SUNKEN, as in dialer.py
                fill(cr, 0, 0, 321, 138, WINDOW)
                fill(cr, 0, 0, 320, 137, SHADOW)
                cr.set_source_surface(art, 1, 1)
                cr.rectangle(1, 1, 319, 136)
                cr.fill()
            a.connect('draw', draw)
            return a
        d = window(n, c.name, {PICTURE: picture})
        d.set_icon_name(ICON)
        p = d.page
        p.move_ctrl(PICTURE, w=321, h=138)
        p.sensitive(HELP, False)
        if login:
            p.text(USER, c.user)
            p.w[PASSWORD].set_input_purpose(Gtk.InputPurpose.PASSWORD)
            p.check(SAVE, self.save)
            if self.save:
                p.text(PASSWORD, SAVED)
            for i in (USER, PASSWORD):
                p.w[i].set_activates_default(True)
        if self.asks_number:
            self.numbers_into(p)
        p.click(DIAL, lambda: self.dial(p, login))
        p.click(CANCEL, self.quit)
        p.click(PROPERTIES, lambda: dry_spawn(['paneless-cpl2', 'netprops', c.uuid]))
        default_button(d, DIAL)
        d.connect('response', lambda *_: self.quit())
        d.connect('focus-in-event', lambda *_: self.again_from_rules(p))
        self.show(d)
        first = p.w[DIAL if not login or c.user and self.save else PASSWORD if c.user else USER]
        first.grab_focus()
        if login and first is not p.w[USER]:
            p.w[USER].select_region(0, 0)

    def numbers_into(self, p):
        p.combo(PHONE, [x.shown for x in self.calls], None)
        p.w[PHONE].set_active(0)
        p.w[PHONE].get_child().set_activates_default(True)
        if PLACE not in p.w:
            return
        data = tapi.load()
        self.places = [(x['id'], x['name']) for x in data['locations']]
        p.combo(PLACE, self.places, (tapi.current(data) or {}).get('id'))
        for i in (1415, PLACE):
            p.sensitive(i, self.ruled)
        if getattr(self, 'hooked', None) is not p:
            self.hooked = p
            p.w[PLACE].connect('changed', lambda *_: self.moved(p))
            p.click(RULES, lambda: dry_spawn(['paneless-cpl2', 'telephon']))
            p.sensitive(RULES, self.ruled)

    def moved(self, p):
        i = p.w[PLACE].get_active_id()
        data = tapi.load()
        if i and int(i) != data['current'] and any(x['id'] == int(i) for x in data['locations']):
            data['current'] = int(i)
            tapi.save(data)
            self.work_out()
            p.combo(PHONE, [x.shown for x in self.calls], None)
            p.w[PHONE].set_active(0)

    def again_from_rules(self, p):
        """back from Dialing Rules or Properties: the numbers may be dialled in another way now"""
        if self.asks_number and not self.busy:
            before, c = self.calls, self.nm.find(self.c.uuid)
            self.c = c or self.c
            self.work_out()
            data = tapi.load()
            if self.calls != before or PLACE in p.w and [(x['id'], x['name']) for x in data['locations']] != self.places:
                self.numbers_into(p)
        return False

    def dial(self, p, login):
        if self.asks_number:
            i, typed = p.w[PHONE].get_active(), p.w[PHONE].get_child().get_text().strip()
            if i > 0:
                self.calls = self.calls[i:] + self.calls[:i]
            elif i < 0 or typed != self.calls[0].shown:            # typed by hand: dialled as it stands there
                data = tapi.load()
                self.calls = [tapi.translate(typed, tapi.current(data), data['cards']) if tapi.current(data) else as_dialed(number(num=typed))]
            self.at = 0
        if not tapi.digits(self.calls[0].dial):
            message(self.win, S('rasdlg', 348, 'You must specify the phone number of the computer or network you want to connect to.'), Gtk.MessageType.WARNING,
                    title=self.win.get_title())
            if PHONE in p.w:
                p.w[PHONE].get_child().grab_focus()
            return
        if login:
            self.go(p, USER, PASSWORD, SAVE)
        else:
            self.left = option(self.c.uuid, 'redials', 3)
            self.start()

    # ---- Connecting
    def start(self):
        c = self.c
        self.busy, self.error, self.active, self.word = True, 0, '', ''
        self.doing = S('rasdlg', 443, 'Opening port...')
        self.close()
        if option(c.uuid, 'progress', True):
            d = window(113, c.name)
            d.set_icon_name(ICON)
            d.connect('realize', lambda w: w.get_window().set_functions(Gdk.WMFunction.MOVE))
            d.connect('response', lambda *_: self.cancel())
            d.page.text(1097, self.doing)
            self.show(d)
        m = tapi.modem(c.data.get('modem', ''))
        if m is None or not m['dev']:
            self.fail(797)
            return
        tapi.release(m['dev'])                                     # Phone Dialer lets go of it; the Fax Service is asked by the program itself
        self.log = Log(self.line)
        self.seen = self.stamp()
        self.poll = GLib.timeout_add(200, self.listen)
        call = self.calls[self.at].dial

        def ready(err=''):
            if err:
                self.fail(err)
                return
            self.agent = nc.PasswordAgent(self.nm, c.uuid, '' if self.kept else self.pw, lambda: self.fail(691))
            self.agent.more = {'dial': call}
            self.agent.register(lambda e: self.fail(e) if e else self.activate())
        if self.user == c.user and (self.kept or not self.save and c.flags == nc.NOT_SAVED):
            ready()
            return
        s = nc.with_login(c, self.user, '' if self.kept else self.pw, self.save)
        if self.kept:                                              # another name with the saved password, which stays where it is
            s['vpn'].pop('secrets', None)
        getattr(self.nm, 'update_keeping', self.nm.update)(c, s, ready)

    @staticmethod
    def stamp():
        try:
            s = os.stat(SAID)
            return s.st_mtime_ns, s.st_size
        except OSError:
            return 0, 0

    def listen(self):
        """how far the call is"""
        if not self.busy:
            self.poll = 0
            return False
        if self.stamp() == self.seen:
            return True
        try:
            with open(SAID) as f:
                words = f.read().split('\n')[:-1]
        except OSError:
            return True
        w = words[-1] if words else ''
        if w != self.word:
            self.word = w
            self.error = self.error or next((WHY.get(x, 651 if x.startswith('MODEM') else 0) for x in words if x.startswith(('MODEM', 'PPP'))), 0)
            if w == 'DIALING':
                self.say(S('rasdlg', 434, 'Dialing %1...').replace('%1', self.calls[self.at].shown))
            elif w.startswith('CONNECT'):
                self.say(S('rasdlg', 428, 'Verifying username and password...'))
        return True

    def state(self, st, reason):
        if self.busy and st == 2 and self.at and self.c.data.get('move') == 'yes':
            self.first_next_time()
        if self.busy and st == 4:
            self.listen()
        super().state(st, reason)

    def first_next_time(self):
        """'Move successful number to top of list'"""
        c = self.nm.find(self.c.uuid)
        n = numbers(c) if c else []
        hit = next((x for x in n if as_dialed(x, tapi.current(), tapi.load()['cards']) == self.calls[self.at]), None)
        if hit:
            n.remove(hit)
            s = {k: dict(v) for k, v in c.settings.items()}
            s['vpn']['data'] = V('a{ss}', dict(c.data, numbers=json.dumps([hit] + n)))
            self.nm.update(c, s, lambda err: None)

    def fail(self, why):
        if self.busy and why in (676, 678, 680, 721) and self.c.data.get('next') == 'yes' and self.at + 1 < len(self.calls):
            self.finish()
            self.at += 1
            self.c = self.nm.find(self.c.uuid) or self.c
            self.start()
            return
        if self.busy:
            self.at = 0
        super().fail(why)


# ------------------------------------------------------------------------------------------------ Alternate Phone Numbers
def edit_number(parent, n, title):
    d = dialog(parent, 'rasdlg', '107')
    d.set_title(title)
    p = d.page
    f = page_fields(p, 1049, 1051, 1054, 1048, (1055, 1056), n or number(country=(tapi.current() or {'country': tapi.home_country()})['country']))
    p.text(1050, n['comment'] if n else '')
    p.w[1051].connect('changed', lambda *_: p.sensitive(1, bool(tapi.digits(p.text(1051)))))
    p.sensitive(1, bool(n))
    for i in (1051, 1050):
        p.w[i].set_activates_default(True)
    default_button(d, 1)
    d.show_all()
    p.w[1051].grab_focus()
    got = f.get(re.sub(r'[\x00-\x1f]', ' ', p.text(1050))[:100]) if d.run() == Gtk.ResponseType.OK else None
    d.destroy()
    return got


def arrows(p, *ids):
    for i, up in zip(ids, (True, False)):
        a, b = Gtk.DrawingArea(), p.w[i]

        def draw(w, cr, b=b, up=up):                               # seven pixels wide, as in the original's button
            x, y = w.get_allocated_width() // 2 - 3, w.get_allocated_height() // 2 - 2
            for off, c in ((0, TEXT),) if b.get_sensitive() else ((1, WINDOW), (0, SHADOW)):
                for r in range(4):
                    k = r if up else 3 - r
                    fill(cr, x + 3 - k + off, y + r + off, 2 * k + 1, 1, c)
        a.connect('draw', draw)
        for ch in b.get_children():
            b.remove(ch)
        b.add(a)
        a.show()
        b.connect('state-flags-changed', lambda _b, _f, a=a: a.queue_draw())


class Alternates:
    def __init__(self, parent, nums, more, move):
        d = self.d = dialog(parent, 'rasdlg', '102')
        p = self.p = d.page
        self.nums = list(nums)
        self.tv = p.w[1012]
        self.st = tapirules.table(self.tv, [('Phone Number', 210), (S('rasdlg', 200, 'Comment'), 100)])
        arrows(p, 1017, 1015)
        p.check(1011, more)
        p.check(1010, move)
        p.click(1013, lambda: self.put(None))
        p.click(1016, lambda: self.put(self.row()))
        p.click(1014, self.delete)
        p.click(1017, lambda: self.shift(-1))
        p.click(1015, lambda: self.shift(1))
        self.tv.get_selection().connect('changed', self.look)
        self.tv.connect('row-activated', lambda *_: self.put(self.row()))
        self.fill(0)

    def row(self):
        return tapirules.row_of(self.tv)

    def fill(self, at):
        self.st.clear()
        for n in self.nums:
            self.st.append([None, as_text(n), n['comment']])
        tapirules.pick(self.tv, at)
        self.look()

    def look(self, *_):
        i = self.row()
        for cid, on in ((1016, i is not None), (1014, i is not None), (1017, bool(i)), (1015, i is not None and i + 1 < len(self.nums))):
            self.p.sensitive(cid, on)

    def put(self, i):
        n = edit_number(self.d, None if i is None else self.nums[i],
                        S('rasdlg', 189, 'Add Alternate Phone Number') if i is None else S('rasdlg', 243, 'Edit Alternate Phone Number'))
        if n:
            if i is None:
                self.nums.append(n)
                i = len(self.nums) - 1
            else:
                self.nums[i] = n
            self.fill(i)

    def delete(self):
        i = self.row()
        if i is not None:
            del self.nums[i]
            self.fill(i)

    def shift(self, by):
        i = self.row()
        if i is not None and 0 <= i + by < len(self.nums):
            self.nums[i], self.nums[i + by] = self.nums[i + by], self.nums[i]
            self.fill(i + by)

    def ask(self):
        self.d.show_all()
        ok = self.d.run() == Gtk.ResponseType.OK
        res = (self.nums, self.p.check(1011), self.p.check(1010)) if ok else None
        self.d.destroy()
        return res


# ------------------------------------------------------------------------------------------------ Properties
def properties(nm, c):
    import netprops
    import trayconf

    class DialupProperties(netprops.ConnProperties):
        def general(self):
            self.modems = tapi.modems()
            if not any(m['id'] == c.data.get('modem') for m in self.modems):
                self.modems.append({'id': c.data.get('modem', ''), 'name': 'Unavailable device (%s)' % c.data.get('modem-name', 'Modem'), 'com': '', 'dev': ''})
            many = len(self.modems) > 1
            p = self.g = DlgPage('rasdlg', '155' if many else '156')
            tv = p.w[1128 if many else 1127]
            tapirules.table(tv, [('', 284 if many else 310)], [[None, 'Modem - %s%s' % (m['name'], ' (%s)' % m['com'] if m['com'] else '')] for m in self.modems])
            tv.set_headers_visible(False)
            self.mv = tv
            tapirules.pick(tv, next(i for i, m in enumerate(self.modems) if m['id'] == c.data.get('modem', '')))
            tv.get_selection().connect('changed', self.changed)
            if many:                                               # one line at a time
                p.check(1119, True)
                arrows(p, 1132, 1131)
                for i in (1119, 1131, 1132):
                    p.sensitive(i, False)
            p.click(1130, self.configure_modem)
            self.nums = numbers(c)
            self.more, self.move = c.data.get('next') == 'yes', c.data.get('move') == 'yes'
            p.text(1125, 'Phone number')
            self.fields = page_fields(p, 1122, 1123, 1126, 1121, (1133, 1134), self.nums[0])
            p.click(1129, self.alternates)
            p.click(1136, self.dialing_rules)
            p.sensitive(1136, self.nums[0]['rules'])
            p.w[1121].connect('toggled', lambda b: p.sensitive(1136, b.get_active()))
            self.icon = trayconf.get('net.conn:' + self.uuid)
            p.check(1120, self.icon)
            p.watch(self.changed, ids=(1120, 1122, 1123, 1126, 1121))
            add_page(self, p, 'General')

        def configure_modem(self):
            import modemprops
            i = tapirules.row_of(self.mv)
            if i is not None and self.modems[i]['com']:
                modemprops.ModemProperties(self, self.modems[i])

        def dialing_rules(self):
            if tapirules.ensure_location(self):
                dry_spawn(['paneless-cpl2', 'telephon'])

        def all_numbers(self):
            return [self.fields.get(self.nums[0]['comment'])] + self.nums[1:]

        def alternates(self):
            got = Alternates(self, [n for n in self.all_numbers() if n['number']], self.more, self.move).ask()
            if got:
                self.nums, self.more, self.move = got[0] or [number()], got[1], got[2]
                self.fields.set(self.nums[0])
                self.changed()

        def options(self):
            p = self.o = DlgPage('rasdlg', '167')
            self.opts = {n: option(self.uuid, n, d) for n, d in (('progress', True), ('prompt', True), ('number', True), ('redials', 3), ('wait', 60))}
            for i, k in ((1284, 'progress'), (1554, 'prompt'), (1285, 'number')):
                p.check(i, self.opts[k])
            for i in (1555, 1286, 1295, 1293, 1551):               # no logon domain, no line that dials by itself, no X.25, one device
                p.sensitive(i, False)
            p.text(1287, str(self.opts['redials']))
            p.combo(1292, [(str(n), S('rasdlg', sid)) for n, sid in netprops.TIMES], None)
            p.w[1292].set_active_id(str(self.opts['wait']))
            p.combo(1291, [(str(n), S('rasdlg', sid, t)) for n, sid, t in IDLE], None)
            idle = c.data.get('idle', '0')
            if not p.w[1291].set_active_id(idle):
                p.w[1291].append(idle, '%s seconds' % idle)
                p.w[1291].set_active_id(idle)
            for i in (1288, 1551, 1293):
                p.hide(i)
            self.redial = False
            p.watch(self.changed, ids=(1284, 1554, 1285, 1287, 1292, 1291))
            add_page(self, p, 'Options')

        def save_options(self):
            super().save_options()
            on = self.o.check(1285)
            if on != option(self.uuid, 'number', True):
                put_option(self.uuid, 'number', on)

        def apply_to(self, fresh):
            s = {k: dict(v) for k, v in fresh.settings.items()}
            v = netprops.Values(s, fresh.kind)
            i = tapirules.row_of(self.mv)
            if i is not None and self.modems[i]['id'] != fresh.data.get('modem'):
                v.text('modem', self.modems[i]['id'])
                v.text('modem-name', self.modems[i]['name'])
            v.text('numbers', json.dumps(self.all_numbers()))
            v.put('next', self.more)
            v.put('move', self.move)
            idle = self.o.w[1291].get_active_id() or '0'
            v.d.pop('idle', None)
            if idle != '0':
                v.d['idle'] = idle
            v.store()
            if self.sec != self.sec0:
                v.put_security(self.sec)
            if self.comp != self.comp0:
                v.put('nobsdcomp', not self.comp)
                v.put('nodeflate', not self.comp)
            return s

        def save(self):
            if not tapi.digits(self.g.text(1123)):
                netprops.pick_tab(self, 0)
                self.g.w[1123].grab_focus()
                return S('rasdlg', 348, 'You must specify the phone number of the computer or network you want to connect to.')
            return super().save()
    return DialupProperties(nm, c)
