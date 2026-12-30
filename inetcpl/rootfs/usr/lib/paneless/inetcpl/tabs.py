"""The six tabs of Internet Options / Internet Properties."""
import json
import os
import re
import shutil
import subprocess
import sys

from cplbase import Gtk, Gdk, Sheet, spawn, edge, fill, rgb, WINDOW, SELBG, FACE
from gi.repository import Gio, GLib, Pango, PangoCairo
import w2kdlg
import advisor
import dialogs as D
import zones as Z
import store as S
from ui import (YES_NO, Page, CheckTree, Node, VTrackbar, ask, check, combo, custom, draw_icon, edit, fill_list, group, icon, listbox,
                push, radio, selected, tell, text, updown)

HOME = 'browser.startup.homepage'
DAYS = 'paneless.ie.history_days'


def shown(urls):
    """Files of this computer as Internet Explorer's Address bar writes them: C:\\WINNT\\Web\\home.htm"""
    def one(u):
        path = Gio.File.new_for_uri(u).get_path() if u.lower().startswith('file:///') else None
        return 'C:' + path.replace('/', '\\') if path else u
    return '|'.join(one(u) for u in urls.split('|'))


def typed(u):
    """C:\\... or D:\\... -> its file:// address, everything else as it is"""
    if not re.match(r'[a-z]:[\\/]', u, re.I):
        return u
    if '/usr/lib/paneless-explorer' not in sys.path:
        sys.path.append('/usr/lib/paneless-explorer')
    import shellns
    path = shellns.from_win(u.replace('/', '\\'))
    return Gio.File.new_for_path(path).get_uri() if path else u


KEEP_ALL = 999                                         # shown until a number has been chosen: nothing is deleted before that


class General(Page):
    def __init__(self, sheet):
        super().__init__('general', 'General', 252, 218, [
            group(7, 7, 238, 62, 'Home page'), icon(14, 19, 'home'),
            text(42, 19, 194, 11, 'You can change which page to use for your home page.'),
            text(43, 34, 29, 8, 'Add&ress:'), edit(1487, 83, 32, 153, 12),
            push(1486, 68, 49, 53, 14, 'Use &Current'), push(1485, 126, 49, 53, 14, 'Use &Default'), push(404, 183, 49, 53, 14, 'Use &Blank'),
            group(7, 74, 238, 55, 'Temporary Internet files'), icon(14, 85, 'cache'),
            text(42, 85, 194, 19, 'Pages you view on the Internet are stored in a special folder for quick viewing later.'),
            push(624, 126, 108, 53, 14, 'Delete &Files...'), push(1490, 183, 108, 53, 14, '&Settings...'),
            group(7, 134, 238, 57, 'History'), icon(14, 146, 'history'),
            text(42, 146, 194, 19, "The History folder contains links to pages you've visited, for quick access to recently viewed pages."),
            text(42, 171, 97, 8, 'Days to &keep pages in history:'), edit(1492, 151, 169, 28, 12, number=True), updown(1493, 178, 169, 11, 12),
            push(1489, 183, 168, 53, 14, 'Clear &History'),
            push(1483, 7, 197, 56, 14, 'C&olors...'), push(1494, 68, 197, 56, 14, 'Fo&nts...'),
            push(1495, 129, 197, 56, 14, '&Languages...'), push(1496, 190, 197, 55, 14, 'Acc&essibility...')])
        self.sheet, br, st = sheet, sheet.br, sheet.st
        self.home = shown(sheet.v[HOME] or '')
        self.days = KEEP_ALL if sheet.v[DAYS] is None or sheet.v[DAYS] < 0 else sheet.v[DAYS]
        self.text(1487, self.home)
        self.text(1492, str(self.days))
        self.w[1492].set_max_length(3)
        self.w[1492].get_style_context().add_class('paneless-tight')      # three digits in the original's narrow field
        self.updown(1493, 1492, 0, 999)
        here = os.environ.get('PANELESS_IE_URL', '')
        self.click(1486, lambda: self.text(1487, shown(here)))
        self.sensitive(1486, bool(re.match(r'(https?|file|ftp)://|about:blank$', here)))
        self.click(1485, lambda: self.text(1487, shown(S.HOME_PAGE)))
        self.click(404, lambda: self.text(1487, 'about:blank'))
        for cid, fn in ((624, D.delete_files), (1490, D.cache_settings), (1489, D.clear_history), (1483, D.colors),
                        (1494, D.fonts), (1495, D.languages), (1496, D.accessibility)):
            self.click(cid, lambda fn=fn: fn(sheet, br, st))
        self.watch(sheet.changed, (1487, 1492))
        self.help({1487: 'The page that opens each time you start Internet Explorer and when you click Home.',
                   1486: 'Makes the page you are viewing your home page. Available when you open this dialog box from Internet Explorer.',
                   1485: 'Goes back to the home page that came with Windows.', 404: 'Starts Internet Explorer with an empty page.',
                   624: 'Deletes the copies of Web pages that are stored on your computer.',
                   1490: 'Changes how much disk space stored pages may use, and where they are kept.',
                   1492: 'Pages you visited longer ago than this are removed from the History folder. With 0, only today is kept. '
                         'Nothing is removed until you choose a number here.',
                   1489: 'Empties the History folder and forgets the words you typed in the Address bar.',
                   1483: 'Changes the colors of text, background and links.', 1494: 'Changes the fonts for pages that do not choose their own.',
                   1495: 'Chooses the languages you prefer for pages that come in more than one.',
                   1496: 'Uses your own colors, fonts and style sheet in place of those of Web pages.'})

    def apply(self, new):
        u = self.text(1487).strip()
        if u != self.home:
            if not u:
                u = 'about:blank'
            u = '|'.join(typed(p.strip()) for p in u.split('|'))
            fixed = '|'.join(p.strip() if re.match(r'[a-z][a-z0-9+.-]*:', p.strip(), re.I) and not re.match(r'[\w.-]+:\d', p.strip())
                             else 'http://' + p.strip() for p in u.split('|') if p.strip())
            if any(not re.match(r'(https?|file|ftp)://\S|about:(blank|home)$', p) for p in fixed.split('|')):
                tell(self.sheet, 'The address of the home page is not valid. It must begin with http://, https:// or file://.', Gtk.MessageType.WARNING)
                return False
            self.home = shown(fixed)
            self.text(1487, self.home)
            new[HOME] = None if fixed == S.HOME_PAGE else fixed
        n = int(self.text(1492) or 0)
        if n != self.days:
            self.days, new[DAYS] = n, n


ZONES = [('internet', 'Internet', "This zone contains all Web sites you haven't placed in other zones", 2),
         ('intranet', 'Local intranet', "This zone contains all Web sites that are on your organization's intranet.", 3),
         ('trusted', 'Trusted sites', 'This zone contains Web sites that you trust not to damage your computer or data.', 4),
         ('restricted', 'Restricted sites', 'This zone contains Web sites that could potentially damage your computer or data.', 1)]
LEVELS = D.LEVELS
LEVEL_NOTE = {
    1: '- The safest way to browse, but also the least functional\n- Scripts, downloads and plug-in content are disabled\n'
       '- Cookies are disabled (some Web sites will not work)\n- Appropriate for sites that might have harmful content',
    2: '- Safe browsing and still functional\n- Prompts before downloading files\n- ActiveX controls will not be downloaded\n'
       '- Appropriate for most Internet sites',
    3: '- Same as Medium, with the same prompts\n- ActiveX controls will not be downloaded\n- Appropriate for sites on your local network (intranet)',
    4: '- Same as Medium: the browser keeps all its safeguards\n- ActiveX controls will not be downloaded\n- Appropriate for sites that you absolutely trust',
    None: 'Custom settings.\n- To change the settings, click Custom Level.\n- To use the recommended settings, click Default Level.'}


class ZoneList(Gtk.DrawingArea):
    """The white list of zones: 32 px icons with the name below, icon view spacing."""
    CELL = 88

    def __init__(self, on_select):
        super().__init__()
        self.sel, self.on_select = 0, on_select
        self.set_can_focus(True)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.KEY_PRESS_MASK)
        self.connect('draw', self.paint)
        self.connect('button-press-event', self.press)
        self.connect('key-press-event', self.key)
        self.connect('focus-in-event', lambda *_: self.queue_draw())
        self.connect('focus-out-event', lambda *_: self.queue_draw())

    def paint(self, w, cr):
        W, H = self.get_allocated_width(), self.get_allocated_height()
        fill(cr, 0, 0, W, H, WINDOW)
        edge(cr, 0, 0, W, H, 'sunken')
        for i, (key, name, _d, _l) in enumerate(ZONES):
            cx = 2 + i * self.CELL + self.CELL // 2
            draw_icon(cr, key, cx - 16, 4)
            lay = self.create_pango_layout(name)
            lay.set_width(66 * Pango.SCALE)
            lay.set_alignment(Pango.Alignment.CENTER)
            if i != self.sel:
                rgb(cr, (0, 0, 0))
            else:
                _ink, r = lay.get_pixel_extents()
                fill(cr, cx - 33 + r.x - 2, 40, r.width + 4, r.height + 1, SELBG if self.has_focus() else FACE)
                rgb(cr, (255, 255, 255) if self.has_focus() else (0, 0, 0))
            cr.move_to(cx - 33, 40)
            PangoCairo.show_layout(cr, lay)
        return True

    def select(self, i):
        i = max(0, min(len(ZONES) - 1, i))
        if i != self.sel:
            self.sel = i
            self.queue_draw()
            self.on_select(i)

    def press(self, w, ev):
        self.grab_focus()
        i = int((ev.x - 2) // self.CELL)
        if 0 <= i < len(ZONES):
            self.select(i)
        return True

    def key(self, w, ev):
        d = {Gdk.KEY_Left: -1, Gdk.KEY_Right: 1, Gdk.KEY_Home: -9, Gdk.KEY_End: 9}.get(ev.keyval)
        if d is None:
            return False
        self.select(self.sel + d)
        return True


class Security(Page):
    def __init__(self, sheet):
        self.list = ZoneList(self.show_zone)
        self.slider = VTrackbar(4, self.moved)
        super().__init__('security', 'Security', 253, 220, [
            text(7, 7, 243, 9, 'Select a Web content &zone to specify its security settings.'), custom(1566, 7, 19, 236, 46),
            icon(7, 78, 'internet', 1518), text(31, 68, 115, 10, 'Zone Name', 1576), text(31, 78, 120, 27, ' ', 1516),
            push(1019, 187, 78, 56, 14, '&Sites...'),
            group(7, 107, 239, 106, 'Security &level for this zone', 1029), custom(1567, 11, 123, 28, 69),
            text(42, 117, 192, 9, 'Move the slider to set the security level for this zone.'),
            text(42, 128, 182, 10, 'Level name', 1578), text(50, 138, 190, 50, ' ', 1568),
            push(1018, 89, 193, 72, 14, '&Custom Level...'), push(1531, 168, 193, 72, 14, '&Default Level')],
            custom={1566: lambda c: self.list, 1567: lambda c: self.slider})
        self.sheet = sheet
        self.z = Z.Zones(sheet.br, sheet.st)
        self.click(1019, self.sites)
        self.click(1018, self.custom)
        self.click(1531, self.default)
        self.show_zone(0)
        if self.z.old:
            GLib.idle_add(sheet.changed)
        level = ('High takes scripts, cookies, downloads and plug-in content away from the Web sites in the zone. The other levels leave them to the browser, '
                 'which protects you in the same way in all zones. No level makes that protection weaker.')
        self.help({1566: 'The four zones of Windows. Click a zone to see its Web sites and settings.', 1567: level, 1568: level, 1578: level,
                   1019: 'Shows the list of Web sites in this zone.', 1018: 'Chooses one by one what Web sites in this zone may do.',
                   1531: 'Goes back to the level Windows recommends for this zone.'})

    def cur(self):
        return self.z.z[ZONES[self.list.sel][0]]

    def bold(self, cid, s):
        self.w[cid].set_text(s)
        a = Pango.AttrList()
        a.insert(Pango.attr_weight_new(Pango.Weight.BOLD))
        self.w[cid].set_attributes(a)

    def show_zone(self, i):
        key, name, desc, _lv = ZONES[i]
        self.set_icon(1518, key)
        self.bold(1576, name)
        self.text(1516, desc)
        self.sensitive(1019, key != 'internet')
        self.level()

    def level(self):
        z = self.cur()
        lv = None if z['custom'] else z['level']
        self.bold(1578, LEVELS.get(lv, 'Custom'))
        self.text(1568, LEVEL_NOTE[lv])
        self.w[1567].set_opacity(0 if lv is None else 1)     # without a level there is no slider
        self.slider.set_sensitive(lv is not None)
        if lv:
            self.slider.set_value(lv - 1)
        self.sensitive(1531, lv != ZONES[self.list.sel][3])

    def moved(self, v):
        self.cur()['level'] = v + 1
        self.level()
        self.sheet.changed()

    def default(self):
        self.cur().update(custom=None, level=ZONES[self.list.sel][3])
        self.level()
        self.sheet.changed()

    def custom(self):
        if D.custom_level(self.sheet, self.cur(), ZONES[self.list.sel][0]):
            self.level()
            self.sheet.changed()

    def sites(self):
        key, name, _d, _l = ZONES[self.list.sel]
        if D.intranet_sites(self.sheet, self.z) if key == 'intranet' else D.zone_sites(self.sheet, self.z, key, name, key, key == 'trusted'):
            self.sheet.changed()

    def apply(self, new):
        if not self.z.changed():
            return None
        was = json.loads(self.z.was)
        for key, name, _d, best in ZONES:
            z = self.z.z[key]
            if not z['custom'] and z['level'] > best and (z['level'] != was[key]['level'] or was[key]['custom']):
                if not ask(self.sheet, 'The recommended security level for this zone is "%s".\n\nThe security level that you have chosen is lower than this.\n\n'
                                       'Are you sure you want to change the security level?' % LEVELS[best], YES_NO, Gtk.MessageType.WARNING, 'Warning!'):
                    return False
        new[Z.PREF] = self.z.value()
        self.z.done()
        return None


class Content(Page):
    def __init__(self, sheet):
        super().__init__('content', 'Content', 252, 218, [
            group(7, 7, 238, 49, 'Content Advisor'), icon(14, 18, 'advisor'),
            text(41, 18, 194, 19, 'Content Advisor helps you control the Web sites that can be viewed on this computer.'),
            push(601, 112, 37, 60, 14, '&Enable...'), push(619, 176, 37, 60, 14, 'Se&ttings...'),
            group(7, 58, 238, 54, 'Certificates'), icon(14, 71, 'certificate'),
            text(41, 70, 193, 17, 'Use certificates to positively identify yourself, certification authorities, and publishers.'),
            push(511, 112, 93, 60, 14, '&Certificates...'), push(515, 176, 93, 60, 14, 'Pu&blishers...'),
            group(7, 115, 238, 97, 'Personal information'), icon(14, 140, 'person'),
            text(41, 137, 128, 26, 'AutoComplete stores previous entries and suggests matches for you.'),
            push(321, 176, 137, 60, 14, 'A&utoComplete...'),
            text(41, 176, 128, 19, 'Microsoft Profile Assistant stores your personal information.'),
            push(1530, 176, 176, 60, 14, 'My P&rofile...')])
        self.click(601, lambda: (advisor.enable(sheet), self.look()))
        self.click(619, lambda: (advisor.change(sheet), self.look()))
        self.look()
        certs = lambda: spawn(['firefox', '--chrome', 'chrome://pippki/content/certManager.xhtml'])
        self.click(511, certs)
        self.click(515, certs)
        self.click(321, lambda: D.autocomplete(sheet, sheet.br, sheet.st))
        self.click(1530, lambda: spawn(['paneless-outlook-express', '-addressbook']))
        self.help({601: 'Turns on or off the list of Web sites that can always or never be opened in Internet Explorer. It needs the supervisor password. '
                        'It counts for everybody who uses this computer, but only in Internet Explorer, not in other programs.',
                   619: 'Changes the list of approved Web sites and the supervisor password.',
                   511: "Opens the browser's certificate manager.", 515: "Opens the browser's certificate manager.",
                   321: 'Chooses what AutoComplete remembers, and clears it.', 1530: 'Opens the Address Book.'})

    def look(self):
        self.w[601].set_label('_Disable...' if advisor.state()['on'] else '_Enable...')
        self.sensitive(619, advisor.installed())

    def apply(self, new):
        pass


def nm_connections():
    """[(name, uuid)] of the dial-up and VPN connections NetworkManager knows."""
    try:
        out = subprocess.run(['nmcli', '-t', '-e', 'yes', '-f', 'UUID,TYPE,NAME', 'connection', 'show'], capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    rows = [line.split(':', 2) for line in out.splitlines()]
    return [(re.sub(r'\\(.)', r'\1', r[2]), r[0]) for r in rows if len(r) == 3 and r[1] in ('gsm', 'cdma', 'pppoe', 'vpn', 'wireguard', 'bluetooth')]


class Connections(Page):
    MODES = (1621, 1622, 1623)

    def __init__(self, sheet):
        super().__init__('connections', 'Connections', 252, 217, [
            icon(7, 8, 'dialup'), text(36, 11, 139, 25, 'Use the Internet Connection Wizard to connect your computer to the Internet.'),
            push(1453, 183, 11, 54, 14, 'Set&up...'),
            group(7, 36, 238, 135, 'Dial-up setti&ngs'), listbox(1559, 14, 49, 165, 49),
            push(1552, 183, 49, 54, 14, 'A&dd...'), push(1549, 183, 67, 54, 14, '&Remove'), push(1457, 183, 84, 54, 14, '&Settings...'),
            radio(1621, 14, 106, 224, 10, 'Never dial a &connection', True),
            radio(1622, 14, 117, 221, 10, 'Dial &whenever a network connection is not present'),
            radio(1623, 14, 128, 224, 10, 'Always dial my default c&onnection'),
            text(14, 142, 50, 8, 'Current default:', 1585), text(74, 142, 108, 8, 'None', 1583), push(1582, 184, 139, 54, 14, 'S&et Default'),
            check(1574, 14, 156, 207, 10, '&Perform system security check before dialing'),
            group(7, 175, 238, 35, 'Local Area Network (LAN) settings'), push(1580, 184, 185, 54, 14, '&LAN Settings...')])
        self.sheet, st = sheet, sheet.st
        self.click(1453, lambda: spawn(['paneless-connect-wizard']))
        self.click(1552, lambda: spawn(['paneless-cpl2', 'netwizard']))
        self.click(1549, self.remove)
        self.click(1457, lambda: spawn(['paneless-cpl2', 'netprops', selected(self.w[1559])[1]]))
        self.click(1580, lambda: D.lan_settings(sheet, sheet.br, st))
        self.check(1621, True)
        self.fill()
        dial = 'Not available. The browser never dials: connections are started from the network icon on the taskbar.'
        self.help({1453: 'Connects this computer to a network.', 1559: 'Your mobile, broadband and virtual private network connections.',
                   1621: dial,
                   1622: dial,
                   1623: dial,
                   1574: 'Not available. No security check is made before a connection is dialed.',
                   1580: 'Changes the proxy server settings of the browser.'})

    def fill(self):
        rows = nm_connections()
        fill_list(self.w[1559], rows)
        for cid in (1549, 1457):
            self.sensitive(cid, bool(rows))
        for cid in (1582, 1585, 1583, 1574, *self.MODES):      # nothing here dials by itself
            self.sensitive(cid, False)

    def remove(self):
        _i, uuid = selected(self.w[1559])
        if uuid and ask(self.sheet, 'Are you sure you want to delete this connection?', YES_NO, Gtk.MessageType.WARNING):
            r = subprocess.run(['nmcli', 'connection', 'delete', 'uuid', uuid], capture_output=True, text=True)
            if r.returncode:
                tell(self.sheet, 'The connection could not be deleted.', Gtk.MessageType.WARNING)
            self.fill()

    def apply(self, new):
        pass


def set_mail_program(a):
    """Mail links, the Start menu and the mail key go through the desktop's own setting (helpers.rc), not through the file types"""
    conf = os.path.join(GLib.get_user_config_dir(), 'xfce4', 'helpers.rc')
    name = a.get_id().removesuffix('.desktop')
    if name != 'paneless-outlook-express':
        name, run = 'custom-MailReader', 'gio launch "%s"' % a.get_filename()
        d = os.path.join(GLib.get_user_data_dir(), 'xfce4', 'helpers')
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, name + '.desktop'), 'w', encoding='utf-8') as f:
            f.write('[Desktop Entry]\nNoDisplay=true\nVersion=1.0\nType=X-XFCE-Helper\nX-XFCE-Category=MailReader\nName=%s\n'
                    'X-XFCE-Commands=%s\nX-XFCE-CommandsWithParameter=gio open "mailto:%%s"\n' % (a.get_name(), run))
    try:
        with open(conf, encoding='utf-8') as f:
            lines = [l for l in f.read().splitlines() if not l.startswith('MailReader=')]
    except OSError:
        lines = []
    os.makedirs(os.path.dirname(conf), exist_ok=True)
    with open(conf + '.new', 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines + ['MailReader=' + name]) + '\n')
    os.replace(conf + '.new', conf)


class Programs(Page):
    # (combo, stored key, handler types, desktop categories that count as such a program)
    ROLES = [(1610, 'html_editor', (), ('TextEditor', 'WebDevelopment')), (301, 'mail', ('x-scheme-handler/mailto',), ()),
             (302, 'news', ('x-scheme-handler/news', 'x-scheme-handler/nntp', 'x-scheme-handler/snews'), ()),
             (313, 'call', ('x-scheme-handler/callto', 'x-scheme-handler/sip', 'x-scheme-handler/tel'), ()),
             (304, 'calendar', ('text/calendar',), ('Calendar',)), (306, 'contacts', ('text/vcard', 'text/x-vcard'), ('ContactManagement',))]

    def __init__(self, sheet):
        rows = [group(7, 7, 238, 140, 'Internet programs'), icon(14, 18, 'programs'),
                text(42, 18, 194, 19, 'You can specify which program Windows automatically uses for each Internet service.')]
        for (cid, *_r), lab, y in zip(self.ROLES, ('&HTML editor:', '&E-mail:', '&Newsgroups:', 'In&ternet call:', '&Calendar:', 'Contact &list:'),
                                      (41, 58, 75, 92, 109, 126)):
            rows += [text(42, y + 1, 50, 11, lab), combo(cid, 92, y, 144)]
        rows += [push(4849, 7, 155, 82, 14, '&Reset Web Settings...'),
                 text(96, 154, 148, 18, 'You can reset Internet Explorer defaults for home and search pages'),
                 check(303, 7, 176, 238, 10, '&Internet Explorer should check to see whether it is the default browser'),
                 check(310, 7, 189, 238, 10, 'Use Internet Explorer for &FTP')]
        super().__init__('programs', 'Programs', 252, 218, rows)
        self.sheet, st = sheet, sheet.st
        apps = [a for a in Gio.AppInfo.get_all() if a.should_show()]
        self.was = {}
        for cid, key, types, cats in self.ROLES:
            can = {}
            for t in types:                                  # only programs that name the type: Notepad opens any text file
                for a in Gio.AppInfo.get_recommended_for_type(t):
                    can.setdefault(a.get_id(), a)
            for a in apps:
                c = (a.get_categories() or '').split(';')
                if any(x in c for x in cats):
                    can.setdefault(a.get_id(), a)
            dflt = Gio.AppInfo.get_default_for_type(types[0], False) if types else None
            cur = (sheet.v['paneless.ie.html_editor'] or 'org.xfce.mousepad.desktop') if key == 'html_editor' else dflt.get_id() if dflt and (types[0].startswith('x-scheme') or dflt.get_id() in can) else st.get('program_' + key, '')
            if dflt and cur == dflt.get_id():
                can.setdefault(cur, dflt)
            if cur not in can:
                cur = ''
            items = sorted(((i, a.get_name()) for i, a in can.items()), key=lambda x: x[1].lower())
            self.combo(cid, ([] if cur else [('', '')]) + items, cur)
            self.was[key] = cur
        self.chk = bool(sheet.v['paneless.ie.check_default'])
        self.check(303, self.chk)
        self.check(310, False)
        self.sensitive(310, False)
        self.click(4849, self.reset)
        self.watch(sheet.changed)
        self.help({1610: 'The program that opens when you click Edit with on the File menu of Internet Explorer.',
                   301: 'The program that opens when you click an e-mail address.', 302: 'The program that opens news: addresses.',
                   313: 'The program that opens addresses for Internet calls.', 304: 'The program that opens calendar files.',
                   306: 'The program that opens address cards.', 4849: 'Goes back to the original search provider and, if you want, the original home page.',
                   303: 'Asks when Internet Explorer starts, if another program opens Web pages.',
                   310: 'Not available. The browser no longer opens FTP addresses.'})

    def reset(self):
        also = Gtk.CheckButton.new_with_mnemonic('Also reset my _home page')
        also.set_active(True)
        yes = ask(self.sheet, 'Do you want to reset your search provider to the original one?', YES_NO, title='Reset Web Settings', extra=also)
        home = also.get_active()
        if yes:
            r = self.sheet.br.delete(reset_search=True)
            if home:
                self.sheet.br.set({HOME: None})
                g = self.sheet.pages[0]
                g.home = shown(S.HOME_PAGE)
                g.text(1487, g.home)
            if r == 'failed':
                tell(self.sheet, 'The search provider could not be reset.', Gtk.MessageType.WARNING)

    def apply(self, new):
        for cid, key, types, _c in self.ROLES:
            i = self.w[cid].get_active_id() or ''
            if i == self.was[key]:
                continue
            self.was[key] = i
            if key == 'html_editor':
                new['paneless.ie.html_editor'] = i or None
                continue
            self.sheet.st.put(**{'program_' + key: i})
            a = Gio.DesktopAppInfo.new(i) if i else None
            for t in types if a else ():
                try:
                    a.set_as_default_for_type(t)
                    if key == 'mail':
                        set_mail_program(a)
                except Exception as e:
                    tell(self.sheet, 'The program could not be made the default: %s' % e, Gtk.MessageType.WARNING)
                    break
        if self.check(303) != self.chk:
            self.chk = self.check(303)
            new['paneless.ie.check_default'] = self.chk


# ----------------------------------------------------------------------------- Advanced
# ('pref', label, pref, value when ticked, value when cleared)  works
# ('fixed', label, ticked, why)                                  what the browser really does; cannot be changed: grey
OLD = 'The browser does not support %s, because it is no longer secure. It always uses newer versions.'
PRINT_BG = ('print.print_bgcolor', 'print.print_bgimages')
ADVANCED = [
    ('Accessibility', 'g-access', [
        ('pref', 'Always expand ALT text for images', 'paneless.ie.alt_text', True, False),
        ('pref', 'Move system caret with focus/selection changes', 'accessibility.browsewithcaret', True, False)]),
    ('Browsing', 'g-browse', [
        ('fixed', 'Always send URLs as UTF-8', True, 'The browser always does this. It cannot be turned off here.'),
        ('fixed', 'Automatically check for Internet Explorer updates', True,
         'The browser is updated together with the rest of the system. This cannot be changed here.'),
        ('pref', 'Close unused folders in History and Favorites', 'paneless.ie.close_folders', True, False),
        ('pref', 'Disable script debugging', 'paneless.ie.no_script_debug', True, False),
        ('pref', 'Display a notification about every script error', 'paneless.ie.script_errors', True, False),
        ('fixed', 'Enable Install On Demand', False, 
         'The browser does not install parts of Windows or other programs for a Web page.'),
        ('fixed', 'Enable offline items to be synchronized on a schedule', False, 
         'The browser does not keep Web pages for offline use.'),
        ('pref', 'Enable page hit counting', 'browser.send_pings', True, False),
        ('fixed', 'Enable page transitions', False, 'The browser does not support the page transitions of Internet Explorer.'),
        ('fixed', 'Enable Personalized Favorites Menu', False, 'The Favorites menu always shows all favorites.'),
        ('pref', 'Notify when downloads complete', 'browser.download.alwaysOpenPanel', True, False),
        ('pref', 'Reuse windows for launching shortcuts', 'browser.link.open_newwindow.override.external', 1, 2),
        ('pref', 'Show friendly HTTP error messages', 'browser.http.blank_page_with_error_response.enabled', False, True),
        ('pref', 'Show friendly URLs', 'paneless.ie.friendly_urls', True, False),
        ('pref', 'Show Go button in Address bar', 'paneless.ie.go_button', True, False),
        ('desktop', 'Show Internet Explorer on the desktop'),
        ('radios', 'Underline links', 'paneless.ie.underline', [('Always', 'always'), ('Hover', 'hover'), ('Never', 'never')]),
        ('pref', 'Use inline AutoComplete', 'browser.urlbar.autoFill', True, False),
        ('pref', 'Use smooth scrolling', 'general.smoothScroll', True, False)]),
    ('HTTP 1.1 settings', 'g-http', [
        ('pref', 'Use HTTP 1.1', 'network.http.version', '1.1', '1.0'),
        ('pref', 'Use HTTP 1.1 through proxy connections', 'network.http.proxy.version', '1.1', '1.0')]),
    ('Microsoft VM', 'g-vm', [
        ('fixed', 'Java console enabled (requires restart)', False, 'The browser does not run Java.'),
        ('fixed', 'Java logging enabled', False, 'The browser does not run Java.'),
        ('fixed', 'JIT compiler for virtual machine enabled (requires restart)', False, 'The browser does not run Java.')]),
    ('Multimedia', 'g-media', [
        ('pref', 'Play animations', 'image.animation_mode', 'normal', 'none'),
        ('pref', 'Play sounds', 'media.volume_scale', '1.0', '0.0'),
        ('pref', 'Play videos', 'media.autoplay.default', 1, 5),
        ('pref', 'Show image download placeholders', 'browser.display.show_image_placeholders', True, False),
        ('pref', 'Show pictures', 'permissions.default.image', 1, 2),
        ('fixed', 'Smart image dithering', False, 
         'The browser shows pictures in all their colors, so there is nothing to dither.')]),
    ('Printing', 'g-print', [('pref', 'Print background colors and images', PRINT_BG, True, False)]),
    ('Search from the Address bar', 'g-search', [
        ('radios', 'When searching', '@search', [('Display results, and go to the most likely site', 'both'),
                                                 ('Do not search from the Address bar', 'off'),
                                                 ('Just display the results in the main window', 'results'),
                                                 ('Just go to the most likely site', 'go')])]),
    ('Security', 'g-security', [
        ('fixed', "Check for publisher's certificate revocation", False, 'The browser does not run programs signed by a publisher, so there is nothing to check.'),
        ('fixed', 'Check for server certificate revocation (requires restart)', True, 'The browser always checks this. It cannot be turned off here.'),
        ('pref', 'Do not save encrypted pages to disk', 'browser.cache.disk_cache_ssl', False, True),
        ('pref', 'Empty Temporary Internet Files folder when browser is closed', '@empty_cache_on_exit', True, False),
        ('fixed', 'Enable Profile Assistant', False, 'The browser never gives your personal information to a Web site by itself.'),
        ('fixed', 'Use Fortezza', False, 'The browser does not support Fortezza.'),
        ('fixed', 'Use PCT 1.0', False, OLD % 'PCT 1.0'), ('fixed', 'Use SSL 2.0', False, OLD % 'SSL 2.0'),
        ('fixed', 'Use SSL 3.0', False, OLD % 'SSL 3.0'), ('fixed', 'Use TLS 1.0', False, OLD % 'TLS 1.0'),
        ('fixed', 'Warn about invalid site certificates', True, 'The browser always warns about invalid certificates. It cannot be turned off here.'),
        ('fixed', 'Warn if changing between secure and not secure mode', False,
         'The browser does not show a message for this. The Address bar shows whether a page is secure.'),
        ('fixed', 'Warn if forms submittal is being redirected', False, 'The browser does not show a message for this.')])]


def advanced_prefs():
    out = ['keyword.enabled']
    for _g, _i, items in ADVANCED:
        for it in items:
            if it[0] == 'pref':
                out += it[2] if isinstance(it[2], tuple) else [it[2]]
            elif it[0] == 'radios' and it[2] != '@search':
                out.append(it[2])
    return out


def desktop_icon(show=None):
    """The Internet Explorer icon: the shortcut is put away in ~/.local/share/paneless/desktop and brought back.
    (A line in ~/Desktop/.hidden did nothing while hidden files are shown.)"""
    try:
        d = subprocess.run(['xdg-user-dir', 'DESKTOP'], capture_output=True, text=True, timeout=5).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        d = ''
    d = d or os.path.expanduser('~/Desktop')
    name, path = 'Internet Explorer.desktop', os.path.join(d, '.hidden')
    here = os.path.join(d, name)
    away = os.path.join(os.environ.get('XDG_DATA_HOME') or os.path.expanduser('~/.local/share'), 'paneless', 'desktop', name)
    try:
        with open(path, encoding='utf-8') as f:
            lines = f.read().splitlines()
    except OSError:
        lines = []
    if show is None:
        return os.path.exists(here) and name not in lines
    try:
        if name in lines:                               # written by an earlier release
            lines = [x for x in lines if x != name]
            if lines:
                with open(path, 'w', encoding='utf-8') as f:
                    f.write('\n'.join(lines) + '\n')
            else:
                os.unlink(path)
        if not show and os.path.exists(here):
            os.makedirs(os.path.dirname(away), exist_ok=True)
            shutil.move(here, away)
        elif show and not os.path.exists(here):
            if os.path.exists(away):
                shutil.move(away, here)
            elif os.path.exists('/etc/skel/Desktop/' + name):
                shutil.copy('/etc/skel/Desktop/' + name, here)
                os.chmod(here, 0o755)
    except OSError:
        pass
    return os.path.exists(here)


class Advanced(Page):
    def __init__(self, sheet):
        self.sheet, v = sheet, sheet.v
        nodes = []
        for g, ic, items in ADVANCED:
            nodes.append(Node('group', g, 0, icon=ic))
            for it in items:
                if it[0] == 'radios':
                    nodes.append(Node('group', it[1], 1, icon=ic))
                    if it[2] == '@search':
                        cur = 'off' if v['keyword.enabled'] is False else 'results'      # the only two things the browser can do
                    else:
                        cur = v[it[2]]
                    nodes += [Node('radio', lab, 2, key=(it, val), radio=it[2], on=val == cur, grey=val in ('both', 'go')) for lab, val in it[3]]
                    continue
                if it[0] == 'pref':
                    names = it[2] if isinstance(it[2], tuple) else (it[2],)
                    on = all(v[n] == it[3] for n in names)
                elif it[0] == 'desktop':
                    on = desktop_icon()
                else:
                    on = it[2]
                nodes.append(Node('check', it[1], 1, key=(it, None), on=bool(on), grey=it[0] == 'fixed'))
        self.tree = CheckTree(nodes, self.toggled)
        self.was = [n.on for n in nodes]
        self.reset = set()
        super().__init__('advanced', 'Advanced', 252, 218, [
            text(7, 7, 60, 11, '&Settings:'), custom(1439, 7, 20, 238, 170), push(1526, 172, 197, 73, 14, '&Restore Defaults')],
            custom={1439: lambda c: self.tree.scrolled()})
        self.click(1526, self.restore)
        self.help({1439: 'Click a check box to turn a setting on or off. Grey settings show what the browser '
                         'really does and cannot be changed; click one to see why.',
                   1526: 'Puts all settings in this list back to the way they were when Windows was installed.'})

    def toggled(self, n):
        it, _val = n.key
        if it[0] == 'fixed':
            tell(self.sheet, it[3])
            return
        if n.grey:
            tell(self.sheet, 'The browser either shows the results of a search or does not search. It never picks a Web site for you.')
            return
        if n.kind == 'radio':
            for m in self.tree.nodes:
                if m.radio == n.radio:
                    m.on = m is n
        else:
            n.on = not n.on
        self.reset.discard(it[1])
        self.sheet.changed()

    def restore(self):
        for n in self.tree.nodes:
            if n.kind == 'group':
                continue
            it, val = n.key
            self.reset.add(it[1])
            if it[0] == 'pref':
                n.on = all(S.dflt_of(x) == it[3] for x in (it[2] if isinstance(it[2], tuple) else (it[2],)))
            elif it[0] == 'desktop':
                n.on = True
            elif it[0] == 'radios':
                n.on = val == ('results' if it[2] == '@search' else S.dflt_of(it[2]))
        self.tree.queue_draw()
        self.sheet.changed()

    def apply(self, new):
        for i, n in enumerate(self.tree.nodes):
            if n.kind == 'group' or (n.on == self.was[i] and n.key[0][1] not in self.reset):
                continue
            self.was[i] = n.on
            it, val = n.key
            back = it[1] in self.reset
            if it[0] == 'pref':
                for name in it[2] if isinstance(it[2], tuple) else (it[2],):
                    new[name] = None if back else it[3] if n.on else it[4]
            elif it[0] == 'desktop':
                n.on = self.was[i] = desktop_icon(n.on) and n.on
            elif it[0] == 'radios' and n.on:
                if it[2] == '@search':
                    new['keyword.enabled'] = False if val == 'off' else None
                else:
                    new[it[2]] = None if back else val
        self.reset.clear()


# ----------------------------------------------------------------------------- the sheet
class InternetOptions(Sheet):
    def __init__(self, title):
        super().__init__(title, 'paneless-inetcpl', apply_cb=self.save)
        self.br, self.st = S.Browser(), S.Store()
        self.v = self.br.get([HOME, DAYS, 'paneless.ie.check_default', 'paneless.ie.html_editor'] + advanced_prefs())
        self.pages = []
        for cls in (General, Security, Content, Connections, Programs, Advanced):
            page = cls(self)
            self.pages.append(page)
            w2kdlg.add_page(self, page)
        w2kdlg.fit_sheet(self)
        self.notebook.connect('button-press-event', self.menu)
        self.connect('button-press-event', self.menu)
        self.failed = False
        self.apply.set_sensitive(False)

    def save(self):
        new, self.failed = {}, False
        for i, page in enumerate(self.pages):
            if page.apply(new) is False:
                self.failed = True
                self.notebook.set_current_page(i)
                return
        if self.br.set(new):
            tell(self, 'Some settings could not be changed, because they are set by the administrator of this computer.', Gtk.MessageType.WARNING)

    def on_apply(self):
        self.save()
        self.apply.set_sensitive(self.failed)

    def on_ok(self):
        if self.apply.get_sensitive():
            self.on_apply()
        if not self.failed:
            self.destroy()

    def menu(self, w, ev):
        """Right-click: the way to everything this dialog does not have."""
        if ev.button != 3 or ev.type != Gdk.EventType.BUTTON_PRESS:
            return False
        m = Gtk.Menu()
        mi = Gtk.MenuItem.new_with_mnemonic('_More Settings...')
        mi.connect('activate', lambda *_: browser_settings())
        m.append(mi)
        m.attach_to_widget(self, None)
        m.show_all()
        m.popup_at_pointer(ev)
        return True


def browser_settings():
    spawn(['firefox', '--preferences'])


def is_default():
    a = Gio.AppInfo.get_default_for_type('x-scheme-handler/http', False)
    return bool(a) and a.get_id() == 'firefox.desktop'


def ask_default():
    """Our own question in place of the browser's (Programs tab: check whether it is the default browser)."""
    if is_default():
        return
    again = Gtk.CheckButton.new_with_mnemonic('_Always perform this check when starting Internet Explorer.')
    again.set_active(True)
    yes = ask(None, 'Internet Explorer is not currently your default browser. Would you like to make it your default browser?', YES_NO,
              title='Internet Explorer', extra=again)
    if yes:
        a = Gio.DesktopAppInfo.new('firefox.desktop')
        for t in ('x-scheme-handler/http', 'x-scheme-handler/https', 'text/html', 'application/xhtml+xml'):
            if a:
                a.set_as_default_for_type(t)
    if not again.get_active():
        S.Browser().set({'paneless.ie.check_default': False})
