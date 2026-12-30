"""The dialogs behind the buttons of Internet Options. Each takes (parent, browser, store)."""
import ipaddress
import os
import re

from cplbase import Gtk, Pango, spawn
import store as S
import zones as Z
from ui import (OK_CANCEL, YES_NO, Page, Swatch, Node, CheckTree, ask, check, combo, custom, dialog, edit, fill_list, group, icon, listbox,
                push, radio, run, selected, tell, text, trackbar, updown)

WARN = Gtk.MessageType.WARNING


def result(parent, r, what):
    """Say so when something could not be deleted now; silence means it is done, as in Windows."""
    if r == 'later':
        tell(parent, '%s will be deleted the next time Internet Explorer starts.' % what)
    elif r == 'failed':
        tell(parent, '%s could not be deleted completely. Close Internet Explorer and try again.' % what, WARN)


# ----------------------------------------------------------------------------- General
def delete_files(parent, br, st):
    p = Page('delfiles', 'Delete Files', 205, 81, [
        icon(7, 7, 'cache'),
        text(32, 7, 166, 8, 'Delete all files in the Temporary Internet Files folder?'),
        text(32, 22, 166, 16, 'You can also delete all your offline content stored locally.'),
        check(1449, 32, 45, 166, 8, '&Delete all offline content'),
        push(1, 94, 60, 50, 14, 'OK'), push(2, 148, 60, 50, 14, 'Cancel')])
    p.sensitive(1449, False)
    p.help({1449: 'The browser does not keep a separate copy of pages for viewing offline, so there is nothing to delete. '
                  'Information saved by Web sites, such as cookies, is not deleted.'})
    if run(dialog(parent, p)):
        result(parent, br.delete('cache'), 'Your temporary Internet files')


def clear_history(parent, br, st):
    if ask(parent, 'Delete all items in your History folder?', OK_CANCEL):
        result(parent, br.delete('history'), 'The items in your History folder')


def shown_path(p):
    """The path as Explorer shows it (display only)."""
    return 'C:' + p.replace('/', '\\')


def cache_settings(parent, br, st):
    freq, cap, smart, where = ('browser.cache.check_doc_frequency', 'browser.cache.disk.capacity',
                               'browser.cache.disk.smart_size.enabled', 'browser.cache.disk.parent_directory')
    v = br.get([freq, cap, smart, where])
    p = Page('settings', 'Settings', 232, 200, [
        icon(7, 7, 'cache'),
        text(35, 7, 181, 8, 'Check for newer versions of stored pages:'),
        radio(618, 35, 18, 134, 10, '&Every visit to the page', True),
        radio(613, 35, 30, 172, 10, 'Every time you &start Internet Explorer'),
        radio(615, 35, 42, 172, 10, '&Automatically'),
        radio(614, 35, 54, 167, 10, '&Never'),
        group(7, 73, 218, 99, 'Temporary Internet files folder'),
        text(14, 86, 60, 8, 'Current location:'),
        text(80, 86, 138, 24, '', 608),
        text(14, 114, 94, 8, 'Amount of &disk space to use:'),
        trackbar(610, 9, 125, 117, 23), edit(611, 134, 126, 52, 12, number=True), updown(626, 187, 125, 11, 18),
        text(195, 128, 17, 12, 'MB'),
        push(605, 14, 150, 65, 14, '&Move Folder...'), push(609, 83, 150, 65, 14, '&View Files...'),
        push(1533, 152, 150, 65, 14, 'View &Objects...'),
        push(1, 121, 179, 50, 14, 'OK'), push(2, 175, 179, 50, 14, 'Cancel')])
    d = dialog(parent, p)
    modes = {618: 1, 613: 0, 615: 3, 614: 2}
    for cid, m in modes.items():
        p.check(cid, v[freq] == m)
    folder = [v[where]]

    def show():
        path = os.path.join(folder[0], 'cache2') if folder[0] else S.cache_dir(br.profile) or os.path.expanduser('~/.cache/mozilla/firefox')
        p.w[608].set_line_wrap(True)
        p.w[608].set_line_wrap_mode(1)                        # paths have no spaces to break at
        p.w[608].set_max_width_chars(1)
        al = Pango.AttrList()
        al.insert(Pango.attr_insert_hyphens_new(False))
        p.w[608].set_attributes(al)
        p.text(608, shown_path(path) if path else '')
    show()
    try:
        fs = os.statvfs(os.path.expanduser('~'))
        top = max(256, min(32767, fs.f_blocks * fs.f_frsize // 2 ** 21))
    except OSError:
        top = 32767
    mb = max(1, min(top, int(v[cap] or 256000) // 1024))
    e, tb = p.w[611], p.w[610]
    tb.set_range(1, top)
    tb.set_increments(max(1, top // 100), max(1, top // 20))
    tb.tick_freq = max(1, top / 10.0)
    e.set_max_length(5)
    busy = [False]

    def link(src):
        if busy[0]:
            return
        busy[0] = True
        if src is tb:
            e.set_text('%d' % tb.get_value())
        elif e.get_text().isdigit():
            tb.set_value(int(e.get_text()))
        busy[0] = False
    e.set_text(str(mb))
    tb.set_value(mb)
    tb.connect('value-changed', lambda *_: link(tb))
    e.connect('changed', lambda *_: link(e))
    p.updown(626, 611, 1, top)

    def move():
        c = Gtk.FileChooserDialog(title='Browse for Folder', transient_for=d, action=Gtk.FileChooserAction.SELECT_FOLDER)
        c.add_buttons('_Cancel', Gtk.ResponseType.CANCEL, '_OK', Gtk.ResponseType.OK)
        r, f = c.run(), c.get_filename()
        c.destroy()
        if r != Gtk.ResponseType.OK or not f:
            return
        if not os.access(f, os.W_OK | os.X_OK) or f.startswith((br.profile or '\0') + '/'):
            tell(d, 'You cannot place the folder here. Try another location.', WARN)
            return
        folder[0] = f
        show()
    p.click(605, move)
    p.click(609, lambda: spawn(['paneless-explore', S.cache_dir(br.profile) or os.path.expanduser('~')]))
    p.click(1533, lambda: spawn(['firefox', 'about:addons']))
    p.help({618: 'The browser asks the Web server for a newer version every time you view a page.',
            613: 'The browser checks for newer versions once each time it is started.',
            615: 'The browser decides from the information sent with the page. This is the recommended setting.',
            614: 'The browser shows the stored version and does not check for a newer one.',
            605: 'Chooses another folder for temporary Internet files. It is used from the next time the browser starts. '
                 'Files already stored are not moved.',
            1533: 'Shows the add-ons that are installed in the browser. ActiveX controls and Java applets are not used.'})

    def accept():
        n = int(e.get_text() or 0)
        if not 1 <= n <= top:
            tell(d, 'Please select a value between 1 and %d for how much disk space temporary Internet files may use.' % top, WARN)
            return False
        new = {}
        m = next((m for cid, m in modes.items() if p.check(cid)), 3)
        if m != v[freq]:
            new[freq] = m
        if n != mb:
            new[cap], new[smart] = n * 1024, False
        if folder[0] != v[where]:
            new[where] = folder[0]
            tell(d, 'The new location will be used the next time Internet Explorer starts.')
        br.set(new)
    run(d, accept)


def colors(parent, br, st):
    names = ['browser.display.foreground_color', 'browser.display.background_color', 'browser.visited_color', 'browser.anchor_color']
    hov = 'paneless.ie.hover_color'
    v = br.get(names + [hov])
    ids = dict(zip((108, 109, 111, 110), names))
    win = all(str(v[n]).lower() == str(S.dflt_of(n)).lower() for n in names[:2])
    p = Page('colors', 'Colors', 257, 116, [
        group(7, 7, 118, 79, 'Colors'), icon(14, 17, 'colors'),
        text(42, 19, 44, 8, '&Text:'), custom(108, 90, 17, 26, 12),
        text(42, 35, 44, 8, '&Background:'), custom(109, 90, 33, 26, 12),
        check(107, 42, 50, 78, 10, 'Use &Windows colors'),
        group(132, 7, 118, 79, 'Links'), icon(140, 17, 'links'),
        text(168, 19, 44, 8, 'V&isited:'), custom(111, 216, 17, 26, 12),
        text(168, 35, 44, 8, 'U&nvisited:'), custom(110, 216, 33, 26, 12),
        check(1524, 168, 50, 75, 10, 'Use &hover color:'),
        text(168, 67, 44, 8, 'H&over:', 1525), custom(112, 216, 65, 26, 12),
        push(1, 146, 95, 50, 14, 'OK'), push(2, 200, 95, 50, 14, 'Cancel')],
        custom={i: (lambda c: Swatch()) for i in (108, 109, 110, 111, 112)})
    for cid, n in ids.items():
        p.w[cid].set(v[n] or S.dflt_of(n))
    p.w[112].set(v[hov] or '#ff0000')
    p.check(107, win)
    p.check(1524, bool(v[hov]))

    def grey(*_):
        for cid in (108, 109):
            p.sensitive(cid, not p.check(107))
        for cid in (112, 1525):
            p.sensitive(cid, p.check(1524))
    p.on(107, 'toggled', grey)
    p.on(1524, 'toggled', grey)
    grey()
    p.help({107: 'Uses black text on a white background, as the current Windows scheme does. Clear it to choose your own colors.',
            1524: 'Changes the color of a link while the mouse pointer is over it.'})

    def accept():
        new = {}
        for cid, n in ids.items():
            c = None if cid in (108, 109) and p.check(107) else p.w[cid].color
            if c is None or str(c).lower() != str(v[n]).lower():
                new[n] = c
        h = p.w[112].color if p.check(1524) else ''
        if h != v[hov]:
            new[hov] = h or None
        br.set(new)
    run(dialog(parent, p), accept)


SCRIPTS = [('Arabic', 'ar'), ('Armenian', 'x-armn'), ('Bengali', 'x-beng'), ('Chinese Simplified', 'zh-CN'),
           ('Chinese Traditional', 'zh-TW'), ('Cyrillic', 'x-cyrillic'), ('Devanagari', 'x-devanagari'), ('Georgian', 'x-geor'),
           ('Greek', 'el'), ('Gujarati', 'x-gujr'), ('Gurmukhi', 'x-guru'), ('Hebrew', 'he'), ('Japanese', 'ja'), ('Korean', 'ko'),
           ('Latin based', 'x-western'), ('Tamil', 'x-tamil'), ('Thai', 'th'), ('User Defined', 'x-unicode')]


def fonts(parent, br, st):
    p = Page('fonts', 'Fonts', 213, 162, [
        text(7, 7, 199, 21, 'The fonts you select here are displayed on Web pages and documents that do not have a specified text font.'),
        text(7, 35, 58, 9, '&Language script:'), combo(1002, 65, 33, 116),
        text(7, 51, 96, 9, '&Web page font:'), listbox(1005, 7, 63, 96, 67),
        text(110, 51, 96, 9, '&Plain text font:'), listbox(1007, 110, 63, 96, 67),
        push(1, 101, 141, 50, 14, 'OK'), push(2, 156, 141, 50, 14, 'Cancel')])
    fams = [f for f in parent.get_pango_context().list_families() if not f.get_name().startswith('PANELESS ')]
    every = sorted({f.get_name() for f in fams}, key=str.lower)
    mono = sorted({f.get_name() for f in fams if f.is_monospace()}, key=str.lower) or every
    names = [n % s for _, s in SCRIPTS for n in ('font.default.%s', 'font.name.serif.%s', 'font.name.sans-serif.%s', 'font.name.monospace.%s')]
    v = br.get(names)
    new, cur = {}, ['x-western']

    def value(n):
        return new.get(n, v.get(n))

    def page_font(s):
        return value('font.name.%s.%s' % (value('font.default.' + s) or 'serif', s)) or 'Times New Roman'

    def pick(tv, fam, name):
        low = [f.lower() for f in fam]
        i = low.index(name.lower()) if name.lower() in low else None
        fill_list(tv, [(f, f) for f in fam], i)
        if i is None:
            tv.get_selection().unselect_all()
        else:
            tv.scroll_to_cell(i, None, True, 0.3, 0)
    loading = [False]

    def load(*_):
        cur[0] = p.w[1002].get_active_id() or 'x-western'
        loading[0] = True
        pick(p.w[1005], every, page_font(cur[0]))
        pick(p.w[1007], mono, value('font.name.monospace.' + cur[0]) or 'Courier New')
        loading[0] = False

    def chosen(tv, mono_list):
        i, f = selected(tv)
        if loading[0] or f is None:
            return
        kind = 'monospace' if mono_list else value('font.default.' + cur[0]) or 'serif'
        new['font.name.%s.%s' % (kind, cur[0])] = f
    p.combo(1002, [(s, n) for n, s in SCRIPTS], 'x-western')
    p.on(1002, 'changed', load)
    load()
    p.w[1005].get_selection().connect('changed', lambda *_: chosen(p.w[1005], False))
    p.w[1007].get_selection().connect('changed', lambda *_: chosen(p.w[1007], True))
    run(dialog(parent, p), lambda: br.set({n: f for n, f in new.items() if f != v.get(n)}))


LANGUAGES = [l.split('|') for l in """af|Afrikaans
sq|Albanian
ar|Arabic
ar-eg|Arabic (Egypt)
ar-sa|Arabic (Saudi Arabia)
ar-ae|Arabic (U.A.E.)
hy|Armenian
eu|Basque
be|Belarusian
bg|Bulgarian
ca|Catalan
zh|Chinese
zh-cn|Chinese (China)
zh-hk|Chinese (Hong Kong SAR)
zh-sg|Chinese (Singapore)
zh-tw|Chinese (Taiwan)
hr|Croatian
cs|Czech
da|Danish
nl|Dutch
nl-be|Dutch (Belgium)
nl-nl|Dutch (Netherlands)
en|English
en-au|English (Australia)
en-ca|English (Canada)
en-ie|English (Ireland)
en-nz|English (New Zealand)
en-za|English (South Africa)
en-gb|English (United Kingdom)
en-us|English (United States)
et|Estonian
fo|Faeroese
fa|Farsi
fi|Finnish
fr|French
fr-be|French (Belgium)
fr-ca|French (Canada)
fr-fr|French (France)
fr-ch|French (Switzerland)
gd|Gaelic (Scotland)
ga|Irish
ka|Georgian
de|German
de-at|German (Austria)
de-de|German (Germany)
de-ch|German (Switzerland)
el|Greek
he|Hebrew
hi|Hindi
hu|Hungarian
is|Icelandic
id|Indonesian
it|Italian
it-ch|Italian (Switzerland)
ja|Japanese
ko|Korean
lv|Latvian
lt|Lithuanian
mk|Macedonian
ms|Malaysian
mt|Maltese
no|Norwegian
nb-no|Norwegian (Bokmal)
nn-no|Norwegian (Nynorsk)
pl|Polish
pt|Portuguese
pt-br|Portuguese (Brazil)
pt-pt|Portuguese (Portugal)
ro|Romanian
ru|Russian
sr|Serbian
sk|Slovak
sl|Slovenian
es|Spanish
es-ar|Spanish (Argentina)
es-mx|Spanish (Mexico)
es-es|Spanish (Spain)
es-us|Spanish (United States)
sv|Swedish
sv-fi|Swedish (Finland)
th|Thai
tr|Turkish
uk|Ukrainian
ur|Urdu
vi|Vietnamese
cy|Welsh
yi|Yiddish
zu|Zulu""".splitlines()]
LANG_NAME = dict(LANGUAGES)


def languages(parent, br, st):
    pref = 'intl.accept_languages'
    v = br.get([pref])[pref] or ''
    tags = [t.strip() for t in v.split(',') if t.strip()]
    p = Page('languages', 'Language Preference', 225, 174, [
        text(7, 7, 211, 27, 'Some Web sites offer content in multiple languages. You can choose several languages below; '
                            'they will be treated in order of priority.'),
        text(7, 41, 42, 11, '&Language:'), listbox(1441, 7, 52, 153, 67),
        push(1442, 168, 52, 50, 14, 'Move &Up'), push(1443, 168, 70, 50, 14, 'Move &Down'),
        push(1445, 168, 88, 50, 14, 'Re&move'), push(1444, 168, 106, 50, 14, '&Add...'),
        push(1, 113, 153, 50, 14, 'OK'), push(2, 168, 153, 50, 14, 'Cancel')])
    d = dialog(parent, p)
    tv = p.w[1441]

    def label(t):
        return '%s [%s]' % (LANG_NAME.get(t.lower(), 'User Defined'), t.lower())

    def show(i=0):
        fill_list(tv, [(label(t), t) for t in tags], i)
        state()

    def state(*_):
        i, _t = selected(tv)
        p.sensitive(1442, i not in (None, 0))
        p.sensitive(1443, i is not None and i < len(tags) - 1)
        p.sensitive(1445, i is not None)

    def shift(by):
        i, _t = selected(tv)
        if i is not None and 0 <= i + by < len(tags):
            tags[i], tags[i + by] = tags[i + by], tags[i]
            show(i + by)

    def remove():
        i, _t = selected(tv)
        if i is not None:
            del tags[i]
            show(min(i, len(tags) - 1))

    def add():
        q = Page('addlang', 'Add Language', 211, 186, [
            text(7, 7, 48, 11, '&Language:'), listbox(1446, 7, 18, 197, 117),
            text(7, 145, 50, 9, 'Use&r defined:'), edit(1447, 69, 142, 135, 14),
            push(1, 100, 165, 50, 14, 'OK'), push(2, 154, 165, 50, 14, 'Cancel')])
        a = dialog(d, q)
        have = {t.lower() for t in tags}
        fill_list(q.w[1446], [(label(t), t) for t, _n in LANGUAGES if t not in have], None)
        q.w[1446].get_selection().set_mode(Gtk.SelectionMode.MULTIPLE)

        def take():
            own = q.text(1447).strip()
            if own and not re.fullmatch(r'[A-Za-z]{2,8}(-[A-Za-z0-9]{1,8})*', own):
                tell(a, 'A user-defined language is a code such as en or en-us.', WARN)
                return False
            m, rows = q.w[1446].get_selection().get_selected_rows()
            for t in [m[r][2] for r in rows] + ([own] if own else []):
                if t.lower() not in {x.lower() for x in tags}:
                    tags.append(t)
        if run(a, take):
            show(len(tags) - 1)
    for cid, cb in ((1442, lambda: shift(-1)), (1443, lambda: shift(1)), (1445, remove), (1444, add)):
        p.click(cid, cb)
    tv.get_selection().connect('changed', state)
    show()

    def canon(t):                                             # en-us -> en-US, as browsers send it
        a = t.split('-')
        return '-'.join([a[0].lower()] + [x.upper() if len(x) == 2 else x for x in a[1:]])

    def accept():
        s = ', '.join(canon(t) for t in tags)
        if s != v:
            br.set({pref: s or None})
    run(d, accept)


def accessibility(parent, br, st):
    col, fnt, siz, sheet = ('browser.display.document_color_use', 'browser.display.use_document_fonts',
                            'paneless.ie.ignore_sizes', 'paneless.ie.user_sheet')
    v = br.get([col, fnt, siz, sheet])
    p = Page('access', 'Accessibility', 226, 162, [
        group(7, 7, 212, 61, 'Formatting'),
        check(1498, 17, 21, 150, 10, 'Ignore &colors specified on Web pages'),
        check(1499, 17, 35, 150, 10, 'Ignore font &styles specified on Web pages'),
        check(1500, 17, 50, 150, 10, 'Ignore font si&zes specified on Web pages'),
        group(7, 73, 212, 60, 'User style sheet'),
        check(1012, 17, 86, 139, 10, 'Format &documents using my style sheet'),
        text(30, 99, 124, 8, 'S&tyle sheet:', 4730), edit(1529, 30, 110, 124, 14),
        push(1525, 161, 110, 50, 14, '&Browse...'),
        push(1, 114, 141, 50, 14, 'OK'), push(2, 169, 141, 50, 14, 'Cancel')])
    d = dialog(parent, p)
    p.check(1498, v[col] == 2)
    p.check(1499, v[fnt] == 0)
    p.check(1500, bool(v[siz]))
    p.check(1012, bool(v[sheet]))
    p.text(1529, v[sheet] or st.get('user_sheet', ''))

    def browse():
        c = Gtk.FileChooserDialog(title='Open', transient_for=d, action=Gtk.FileChooserAction.OPEN)
        c.add_buttons('_Cancel', Gtk.ResponseType.CANCEL, '_Open', Gtk.ResponseType.OK)
        for name, pat in (('Stylesheets', '*.css'), ('All Files', '*')):
            f = Gtk.FileFilter()
            f.set_name(name)
            f.add_pattern(pat)
            c.add_filter(f)
        if c.run() == Gtk.ResponseType.OK:
            p.text(1529, c.get_filename())
        c.destroy()
    p.click(1525, browse)

    def grey(*_):
        for cid in (4730, 1529, 1525):
            p.sensitive(cid, p.check(1012))
    p.on(1012, 'toggled', grey)
    grey()

    def accept():
        f = os.path.expanduser(p.text(1529).strip())
        if p.check(1012) and not (f.lower().endswith('.css') and os.path.isfile(f)):
            tell(d, 'The style sheet you selected could not be found.', WARN)
            return False
        want = {col: 2 if p.check(1498) else None if v[col] == 2 else v[col], fnt: 0 if p.check(1499) else None if v[fnt] == 0 else v[fnt],
                siz: p.check(1500), sheet: f if p.check(1012) else ''}
        br.set({n: x for n, x in want.items() if x != v[n]})
        st.put(user_sheet=f)
    run(d, accept)


# ----------------------------------------------------------------------------- Security
def zone_sites(parent, zs, zone, title, iconname, secure):
    """The Web sites of a zone. Kept in the sheet until OK or Apply there."""
    z = zs.z[zone]
    before = list(z['sites'])
    rows = [icon(9, 11, iconname),
            text(37, 11, 206, 17, 'You can add and remove Web sites from this zone. All Web sites in this zone will use the zone\'s security settings.'),
            text(9, 47, 150, 8, 'A&dd this Web site to the zone:'), edit(1010, 9, 57, 177, 12), push(1028, 193, 56, 50, 14, '&Add'),
            text(9, 78, 98, 8, '&Web sites:'), listbox(1026, 9, 88, 177, 49), push(1003, 193, 88, 50, 14, '&Remove'),
            push(1, 136, 168, 50, 14, 'OK'), push(2, 193, 168, 50, 14, 'Cancel')]
    if secure:
        rows.append(check(1023, 9, 142, 234, 10, 'Require &server verification (https:) for all sites in this zone'))
    p = Page('sites', title, 252, 191, rows)
    d = dialog(parent, p, title)
    if secure:
        p.check(1023, z['https'])
        p.help({1023: 'Only addresses that begin with https:// can be added to the list.'})
    if zone == 'restricted':
        p.help({1010: 'Type the address of a Web site, for example www.example.com. It counts for http and https, and for all names that end with it.'})

    def show():
        fill_list(p.w[1026], [(s, s) for s in z['sites']])
        p.sensitive(1003, bool(z['sites']))

    def add():
        s, bad = Z.site(p.text(1010), secure and p.check(1023))
        if bad:
            tell(d, bad, WARN)
            return False
        if zs.where(s):
            tell(d, 'The site you specified already exists in a zone.  Please remove the site from that zone before adding it to the current zone.', WARN)
            return False
        z['sites'].append(s)
        p.text(1010, '')
        show()
        return True

    def remove():
        i, _s = selected(p.w[1026])
        if i is not None:
            del z['sites'][i]
            show()
    p.click(1028, add)
    p.click(1003, remove)
    p.on(1010, 'changed', lambda e: p.sensitive(1028, bool(e.get_text().strip())))
    p.sensitive(1028, False)
    show()

    def accept():
        return add() if p.text(1010).strip() else True       # an address still in the box belongs to the list too
    if run(d, accept):
        if secure:
            z['https'] = p.check(1023)
        return z['sites'] != before or secure
    z['sites'][:] = before
    return False


def intranet_sites(parent, zs):
    z = zs.z['intranet']
    p = Page('intranet', 'Local intranet', 250, 106, [
        icon(7, 7, 'intranet'),
        text(34, 7, 209, 17, 'Use the settings below to define which Web sites are included in the local intranet zone.'),
        check(1011, 34, 34, 209, 10, 'Include all local (intranet) sites not listed in other &zones'),
        check(1008, 34, 47, 209, 10, 'Include all sites that bypass the &proxy server'),
        check(1540, 34, 60, 209, 10, 'Include all &network paths (UNCs)'),
        push(1532, 85, 87, 50, 14, '&Advanced...'), push(1, 139, 87, 50, 14, 'OK'), push(2, 193, 87, 50, 14, 'Cancel')])
    d = dialog(parent, p)
    before = list(z['sites'])
    p.check(1011, z['local'])
    p.check(1008, z['bypass'])
    p.check(1540, False)
    p.sensitive(1540, False)
    p.help({1011: 'Names without a dot, such as http://server.', 1008: 'Addresses under Exceptions in the proxy settings, while a proxy server is in use.',
            1540: 'Not available. Folders of other computers open in Windows Explorer, not as Web pages.'})
    p.click(1532, lambda: zone_sites(d, zs, 'intranet', 'Local intranet', 'intranet', True))
    if run(d):
        z['local'], z['bypass'] = p.check(1011), p.check(1008)
        return True
    z['sites'][:] = before
    return False


# (name, choices, what the browser does by itself, key in zones.py or None). Without a key the browser has nothing that could be chosen.
DEP = ('Disable', 'Enable', 'Prompt')
CUSTOM = [
    ('ActiveX controls and plug-ins', 'g-browse', [
        ('Download signed ActiveX controls', DEP, 'Disable', None),
        ('Download unsigned ActiveX controls', DEP, 'Disable', None),
        ('Initialize and script ActiveX controls not marked as safe', DEP, 'Disable', None),
        ('Run ActiveX controls and plug-ins', ('Administrator approved',) + DEP, 'Enable', 'plugins'),
        ('Script ActiveX controls marked safe for scripting', DEP, 'Disable', None)]),
    ('Cookies', 'g-http', [
        ('Allow cookies that are stored on your computer', DEP, 'Enable', 'cookies'),
        ('Allow per-session cookies (not stored)', DEP, 'Enable', 'session')]),
    ('Downloads', 'g-http', [
        ('File download', ('Disable', 'Enable'), 'Enable', 'download'),
        ('Font download', DEP, 'Enable', 'font')]),
    ('Microsoft VM', 'g-vm', [
        ('Java permissions', ('Custom', 'Disable Java', 'High safety', 'Low safety', 'Medium safety'), 'Disable Java', None)]),
    ('Miscellaneous', 'g-browse', [('Submit nonencrypted form data', DEP, 'Enable', 'submit')]),
    ('Scripting', 'g-browse', [
        ('Active scripting', DEP, 'Enable', 'script'),
        ('Scripting of Java applets', DEP, 'Disable', None)])]
WHY = {'Prompt': 'The browser cannot ask each time. Choose Enable or Disable.', 'Administrator approved': 'The browser has no list of approved controls.',
       None: 'The browser does not run ActiveX controls or Java, so this cannot be changed.'}


def custom_level(parent, z, zone):
    """True if the zone was changed"""
    now = Z.rules(z)
    nodes = []
    for g, ic, items in CUSTOM:
        nodes.append(Node('group', g, 0, icon=ic))
        for name, opts, real, key in items:
            nodes.append(Node('group', name, 1, icon=ic))
            nodes += [Node('radio', o, 2, key=(key, o), radio=name, on=o == real, grey=key is None or o not in ('Disable', 'Enable')) for o in opts]
    tree = CheckTree(nodes, None)
    p = Page('custom', 'Security Settings', 231, 234, [
        text(7, 7, 217, 8, '&Settings:'), custom(1024, 7, 19, 217, 145),
        group(7, 170, 217, 37, 'Reset custom settings'),
        text(12, 186, 30, 8, '&Reset to:', 1021), combo(1022, 47, 184, 115), push(1020, 168, 183, 50, 14, 'R&eset'),
        push(1, 119, 213, 50, 14, 'OK'), push(2, 174, 213, 50, 14, 'Cancel')],
        custom={1024: lambda c: tree.scrolled()})
    d = dialog(parent, p)
    ask_it = 'Are you sure you want to change the security settings for this zone?'

    def show(rules):
        now.update(rules)
        for n in nodes:
            if n.kind == 'radio' and n.key[0]:
                n.on = n.key[1] == ('Disable' if now[n.key[0]] == Z.NO else 'Enable')
        tree.queue_draw()

    def toggle(n):
        if n.grey:
            tell(d, WHY[n.key[1] if n.key[0] else None])
        else:
            show({n.key[0]: Z.NO if n.key[1] == 'Disable' else Z.OK})
    tree.on_toggle = toggle
    show({})
    p.combo(1022, [(str(i), LEVELS[i]) for i in (1, 2, 3, 4)], str(Z.DEFAULT[zone]))
    p.click(1020, lambda: ask(d, ask_it, YES_NO, WARN, 'Warning!') and show(Z.HIGH if p.w[1022].get_active_id() == '1' else Z.FREE))
    p.help({1024: 'What Web sites in this zone may do. Disable takes something away from them. Enable leaves it as the browser itself handles it; '
                  'its own protection stays on in every zone. Grey choices do not exist in the browser.',
            1022: 'High takes away scripts, cookies, downloads and plug-in content. The other levels leave everything to the browser.'})
    if run(d, lambda: now == Z.rules(z) or bool(ask(d, ask_it, YES_NO, WARN, 'Warning!'))) and now != Z.rules(z):
        z['custom'] = dict(now)
        return True
    return False


LEVELS = {1: 'High', 2: 'Medium', 3: 'Medium-low', 4: 'Low'}


# ----------------------------------------------------------------------------- Content
def autocomplete(parent, br, st):
    ids = {756: 'browser.urlbar.suggest.history', 757: 'browser.formfill.enable', 759: 'signon.autofillForms', 761: 'signon.rememberSignons'}
    v = br.get(ids.values())
    p = Page('autocomplete', 'AutoComplete Settings', 206, 188, [
        text(7, 7, 192, 23, "AutoComplete lists possible matches from entries you've typed before."),
        group(7, 32, 192, 66, 'Use AutoComplete for'),
        check(756, 13, 47, 179, 10, 'Web &addresses'), check(757, 13, 58, 179, 10, '&Forms'),
        check(759, 13, 70, 179, 10, 'User names and &passwords on forms'), check(761, 25, 81, 168, 10, 'P&rompt me to save passwords'),
        group(7, 101, 192, 54, 'Clear AutoComplete history'),
        push(758, 15, 114, 82, 14, '&Clear Forms'), push(760, 104, 114, 82, 14, 'C&lear Passwords'),
        text(15, 133, 177, 17, 'To clear Web address entries, on the General tab in Internet Options, click Clear History.'),
        push(1, 93, 167, 50, 14, 'OK'), push(2, 149, 167, 50, 14, 'Cancel')])
    d = dialog(parent, p)
    for cid, n in ids.items():
        p.check(cid, bool(v[n]))

    def grey(*_):
        p.sensitive(761, p.check(759))
    p.on(759, 'toggled', grey)
    grey()

    def forms():
        if ask(d, 'Clear all previously saved form entries except passwords?', OK_CANCEL):
            result(d, br.delete('forms'), 'Your saved form entries')

    def passwords():
        if ask(d, 'Clear all previously saved form passwords?', OK_CANCEL):
            result(d, br.delete('passwords'), 'Your saved passwords')
    p.click(758, forms)
    p.click(760, passwords)
    p.help({756: 'Lists addresses you visited before while you type in the Address bar.',
            757: 'Remembers what you type in boxes on Web pages and offers it again.',
            759: 'Fills in user names and passwords that you saved.',
            761: 'Asks whether to save a user name and password when you type them on a Web page.'})

    def accept():
        want = {n: p.check(cid) for cid, n in ids.items()}
        if not want[ids[759]]:
            want[ids[761]] = False
        br.set({n: x for n, x in want.items() if x != v[n]})
    run(d, accept)


# ----------------------------------------------------------------------------- Connections: proxy
PX = 'network.proxy.'
PROXY = [PX + n for n in ('type', 'autoconfig_url', 'http', 'http_port', 'ssl', 'ssl_port', 'socks', 'socks_port',
                          'share_proxy_settings', 'no_proxies_on')]
HOSTRE = re.compile(r'[A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?|\[[0-9A-Fa-f:]+\]')


def exceptions_to_firefox(s, local):
    """Windows' list ("*.example.com; 10.*") as Firefox wants it. Returns (value, entries it cannot express)."""
    out, bad = ['<local>'] if local else [], []
    for e in (x.strip() for x in re.split(r'[;,\s]+', s)):
        h = re.sub(r'^[a-z*]+://', '', e.lower()).rstrip('/')
        if not h or h == '<local>':
            continue
        m = re.fullmatch(r'(\d{1,3}(?:\.\d{1,3}){0,2})\.\*(?:\.\*)*', h)
        if m:
            q = m.group(1).split('.')
            h = '%s/%d' % ('.'.join(q + ['0'] * (4 - len(q))), 8 * len(q))
        elif h.startswith('*.'):
            h = h[1:]
        elif h.startswith('*') and '*' not in h[1:]:
            h = h[1:]
        try:
            if '/' in h:
                ipaddress.ip_network(h, strict=False)
        except ValueError:
            h = '*'
        if re.fullmatch(r'\.?[a-z0-9._-]+(:\d+)?|[0-9a-f.:]+(/\d+)?|\[[0-9a-f:]+\](:\d+)?', h):
            out.append(h)
        else:
            bad.append(e)
    return ', '.join(out), bad


def split_proxy(host, port, default=80):
    """'http://proxy:8080/' and a port box -> (host, port), or None if it is not an address."""
    h = re.sub(r'^[a-z]+://', '', host.strip().lower()).rstrip('/')
    m = re.fullmatch(r'(.*?):(\d+)', h) if not h.startswith('[') or ']:' in h else None
    if m:
        h, port = m.group(1), port or m.group(2)
    if not HOSTRE.fullmatch(h):
        return None
    port = int(port or default)
    return (h, port) if 0 < port < 65536 else None


def lan_settings(parent, br, st):
    v = br.get(PROXY)
    t = v[PX + 'type']
    last = st.get('lan', {})
    mine = last.get('type') == t                       # nobody changed it on the browser's own page since
    p = Page('lan', 'Local Area Network (LAN) Settings', 252, 174, [
        group(7, 7, 238, 77, 'Automatic configuration'),
        text(14, 18, 224, 16, 'Automatic configuration may override manual settings.  To ensure the use of manual settings, '
                              'disable automatic configuration.'),
        check(1573, 14, 39, 218, 10, '&Automatically detect settings'),
        check(1569, 14, 52, 208, 10, 'Use automatic configuration &script'),
        text(26, 68, 33, 8, 'Add&ress', 1572), edit(1571, 59, 65, 123, 14),
        group(7, 88, 238, 59, 'Proxy server'), check(1570, 14, 101, 206, 10, 'Use a pro&xy server'),
        text(26, 117, 31, 8, 'Addr&ess:', 1471), edit(1460, 59, 115, 61, 12),
        text(130, 117, 18, 8, 'Por&t:', 1410), edit(1461, 150, 115, 32, 12, number=True),
        push(1555, 188, 114, 50, 14, 'Advan&ced...'), check(1119, 26, 131, 147, 11, '&Bypass proxy server for local addresses'),
        push(1, 139, 153, 50, 14, 'OK'), push(2, 195, 153, 50, 14, 'Cancel')])
    d = dialog(parent, p)
    p.check(1573, last.get('auto') if mine else t == 4)
    p.check(1569, last.get('script') if mine else t == 2)
    p.check(1570, last.get('proxy') if mine else t == 1)
    p.text(1571, v[PX + 'autoconfig_url'] or '')
    p.text(1460, v[PX + 'http'] or '')
    p.text(1461, str(v[PX + 'http_port'] or ''))
    nop = v[PX + 'no_proxies_on'] or ''
    p.check(1119, '<local>' in nop)
    kept = last.get('exceptions', '')
    own = exceptions_to_firefox(kept, '<local>' in nop)[0] == nop
    adv = {'same': bool(v[PX + 'share_proxy_settings']) or not (v[PX + 'ssl'] or v[PX + 'socks']),
           'ssl': (v[PX + 'ssl'] or '', v[PX + 'ssl_port'] or ''), 'socks': (v[PX + 'socks'] or '', v[PX + 'socks_port'] or ''),
           'ftp': tuple(last.get('ftp', ('', ''))), 'gopher': tuple(last.get('gopher', ('', ''))),
           'exceptions': kept if own else '; '.join(x.strip() for x in nop.split(',') if x.strip() and x.strip() != '<local>')}

    def grey(*_):
        for cid in (1572, 1571):
            p.sensitive(cid, p.check(1569))
        for cid in (1471, 1460, 1410, 1461, 1555, 1119):
            p.sensitive(cid, p.check(1570))

    def advanced():
        r = proxy_advanced(d, dict(adv, http=(p.text(1460), p.text(1461))))
        if r:
            adv.update(r)
            p.text(1460, r['http'][0])
            p.text(1461, str(r['http'][1]))
    p.click(1555, advanced)
    p.on(1569, 'toggled', grey)
    p.on(1570, 'toggled', grey)
    grey()
    p.help({1573: 'Looks for proxy settings on your network. The browser uses this only if no script and no proxy server is chosen below.',
            1569: 'Uses the proxy settings in a script on your network. The browser then ignores the proxy server below.',
            1570: 'Connects to the Internet through a proxy server.',
            1119: 'Connects directly to addresses without a dot, such as http://server.'})

    def accept():
        auto, script, proxy = p.check(1573), p.check(1569), p.check(1570)
        new = {}
        if script:
            u = p.text(1571).strip()
            if not re.match(r'(https?|file)://.', u):
                tell(d, 'Type the address of the configuration script. It begins with http://, https:// or file://.', WARN)
                return False
            new[PX + 'autoconfig_url'] = u
        if proxy:
            http = split_proxy(p.text(1460), p.text(1461)) if p.text(1460).strip() else None
            others = [split_proxy(*adv[k]) for k in ('ssl', 'socks') if adv[k][0]] if not adv['same'] else []
            if p.text(1460).strip() and not http or None in others:
                tell(d, 'The address of the proxy server is not valid.', WARN)
                return False
            if not http and not others:
                if not ask(d, "The settings for the proxy server you've chosen to use are blank. Do you want to turn off the proxy connection?", YES_NO, WARN):
                    return False
                proxy = False
        if proxy:
            value, bad = exceptions_to_firefox(adv['exceptions'], p.check(1119))
            if bad:
                tell(d, 'The browser cannot use these exceptions, so it will use the proxy server for them:\n%s' % '; '.join(bad), WARN)
            ssl = http if adv['same'] else split_proxy(*adv['ssl']) if adv['ssl'][0] else None
            socks = None if adv['same'] or not adv['socks'][0] else split_proxy(*adv['socks'], default=1080)
            for k, hp in (('http', http), ('ssl', ssl), ('socks', socks)):
                new[PX + k], new[PX + k + '_port'] = hp or (None, None)
            new[PX + 'share_proxy_settings'], new[PX + 'no_proxies_on'] = adv['same'], value
        kind = 2 if script else 1 if proxy else 4 if auto else None
        new[PX + 'type'] = kind
        bad = br.set(new)
        if bad:
            tell(d, 'The browser did not accept these settings.', WARN)
            return False
        st.put(lan={'type': kind if kind is not None else S.dflt_of(PX + 'type'), 'auto': auto, 'script': script, 'proxy': proxy,
                    'ftp': adv['ftp'], 'gopher': adv['gopher'], 'exceptions': adv['exceptions']})
    run(d, accept)


def proxy_advanced(parent, a):
    rows = [group(7, 7, 225, 118, 'Servers'), icon(14, 18, 'proxy'),
            text(42, 18, 46, 10, 'Type'), text(88, 18, 107, 10, 'Proxy address to use'), text(195, 18, 30, 10, 'Port')]
    kinds = (('http', '&HTTP:', 1103, 1108, 32), ('ssl', '&Secure:', 1105, 1109, 47), ('ftp', '&FTP:', 1106, 1110, 62),
             ('gopher', '&Gopher:', 1107, 1111, 77), ('socks', 'So&cks:', 1112, 1113, 92))
    for _k, lab, hid, pid, y in kinds:
        rows += [text(42, y + 1, 46, 10, lab), edit(hid, 88, y, 99, 12), text(189, y + 1, 4, 10, ':'), edit(pid, 195, y, 27, 12, number=True)]
    rows += [check(1118, 42, 109, 172, 10, '&Use the same proxy server for all protocols'),
             group(7, 130, 225, 67, 'Exceptions'), icon(14, 141, 'proxy'),
             text(42, 141, 183, 10, 'Do &not use proxy server for addresses beginning with:'), edit(1104, 42, 155, 183, 21, multi=True),
             text(42, 181, 183, 10, 'Use semicolons ( ; ) to separate entries.'),
             push(1, 129, 203, 50, 14, 'OK'), push(2, 183, 203, 50, 14, 'Cancel')]
    p = Page('proxy', 'Proxy Settings', 241, 223, rows)
    d = dialog(parent, p)
    own = {}
    for k, _l, hid, pid, _y in kinds:
        own[k] = a[k]
        p.text(hid, a[k][0])
        p.text(pid, str(a[k][1] or ''))
    buf = p.w[1104].get_buffer()
    buf.set_text(a['exceptions'])
    p.check(1118, a['same'])

    def same(*_):
        on = p.check(1118)
        for k, _l, hid, pid, _y in kinds[1:]:
            if on:
                if p.w[hid].get_sensitive():
                    own[k] = (p.text(hid), p.text(pid))
                src = ('', '') if k == 'socks' else (p.text(1103), p.text(1108))
            else:
                src = own[k]
            p.text(hid, src[0])
            p.text(pid, str(src[1] or ''))
            p.sensitive(hid, not on and k not in ('ftp', 'gopher'))
            p.sensitive(pid, not on and k not in ('ftp', 'gopher'))
    p.on(1118, 'toggled', same)
    for cid in (1103, 1108):
        p.on(cid, 'changed', lambda *_: p.check(1118) and same())
    if a['same']:
        same()
    for cid in (1106, 1110, 1107, 1111):
        p.sensitive(cid, False)
    note = 'Not available. The browser no longer opens %s addresses.'
    p.help({1106: note % 'FTP', 1110: note % 'FTP', 1107: note % 'Gopher', 1111: note % 'Gopher',
            1104: 'Addresses that are reached without the proxy server, for example *.example.com or 192.168.*'})
    out = {}

    def accept():
        for k, _l, hid, pid, _y in kinds:
            keep = p.check(1118) and k != 'http'
            out[k] = own[k] if keep else (p.text(hid).strip(), p.text(pid).strip())
        out['same'] = p.check(1118)
        out['exceptions'] = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False).strip()
    return out if run(d, accept) else None
