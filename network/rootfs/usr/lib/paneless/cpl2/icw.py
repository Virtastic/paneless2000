"""Internet Connection Wizard (icwconn1.exe / inetcfg.dll): how this computer reaches the Internet, the proxy settings of the browser
and, on request, the mail account. Texts and layout: icwconn1.exe dialogs 100, 103, 104, 112, inetcfg.dll dialogs 2044, 2045, 2049.
Signing up with an Internet service provider went through Microsoft's referral service, which has ended, and needs a modem: grey."""
import os
import re
import subprocess
import sys

from cplbase import Gtk, GLib, spawn, message
from hdwwiz import text
from wizard97 import H, W, Exterior, Interior, Wizard, art_globe, radio, sized

sys.path.insert(0, os.environ.get('PANELESS_INETCPL_LIB', '/usr/lib/paneless/inetcpl'))
import store as S  # noqa: E402
import dialogs as LAN  # noqa: E402  (the same functions as Internet Options > Connections > LAN Settings)
from ui import YES_NO, ask  # noqa: E402

PX = LAN.PX
ROWS = (('http', '_HTTP:'), ('ssl', '_Secure:'), ('ftp', '_FTP:'), ('gopher', '_Gopher:'), ('socks', 'So_cks:'))


def modem():
    """a modem to dial with: one for the telephone line, or the mobile one NetworkManager knows"""
    try:
        import dialup
        if dialup.ready():
            return True
    except ImportError:
        pass
    try:
        out = subprocess.run(['nmcli', '-t', '-f', 'TYPE', 'device'], capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        return False
    return 'gsm' in out.split()


def online():
    try:
        out = subprocess.run(['nmcli', '-t', '-f', 'STATE', 'general'], capture_output=True, text=True, timeout=5,
                             env={**os.environ, 'LC_ALL': 'C'}).stdout
    except (OSError, subprocess.SubprocessError):
        return True
    return out.startswith('connected')


# pages of exactly the wizard's size: GTK would make room for the longest text at its narrowest
class First(Exterior):
    def do_get_preferred_width(self):
        return W, W

    def do_get_preferred_height(self):
        return H, H


class Inner(Interior):
    def do_get_preferred_width(self):
        return W, W

    def do_get_preferred_height(self):
        return H, H


class InternetConnectionWizard(Wizard):
    title = 'Internet Connection Wizard'
    art = big = staticmethod(art_globe)
    icon_name = 'paneless-icw'

    def __init__(self, *_):
        self.br, self.st = S.Browser(), S.Store()
        self.v = self.br.get(LAN.PROXY)
        super().__init__()

    def exterior(self, name, title):
        p = First(title, art_globe, art_globe)
        self.stack.add_named(p, name)
        return p

    def interior(self, name, title, sub):
        p = Inner(title, sub, art_globe)
        self.stack.add_named(p, name)
        return p

    def pages(self):
        last, v = self.st.get('lan', {}), self.v
        mine = last.get('type') == v[PX + 'type']

        p = self.exterior('welcome', 'Welcome to the Internet Connection Wizard')
        p.at(text('The Internet Connection wizard helps you connect your computer to the Internet.  You can use this wizard to set up a new or '
                  'existing Internet account.'), 174, 60, 306)
        first = None
        self.start = []
        for k, t in enumerate(('I want to _sign up for a new Internet account. (My telephone line is connected to my modem.)',
                               'I want to transfer my _existing Internet account to this computer. (My telephone line is connected to my modem.)',
                               'I want to set up my Internet connection _manually, or I want to connect through a local area network (LAN).')):
            r = p.at(radio(t, first), 174, 110 + 42 * k, 312)
            lb = r.get_child(); lb.set_line_wrap(True); lb.set_max_width_chars(1); lb.set_size_request(290, 28); lb.set_xalign(0)
            r.set_sensitive(k == 2)
            first = first or r
            self.start.append(r)
        self.start[2].set_active(True)
        p.at(text('To leave your Internet settings unchanged, click Cancel.'), 174, 246, 306)
        p.at(text('To learn more about the Internet, click Tutorial.'), 174, 272, 216)
        p.at(sized('_Tutorial', lambda: spawn(['paneless-help', 'internet.htm'])), 411, 268)

        p = self.interior('how', 'Setting up your Internet connection', '')
        p.at(text('If you have an Internet service provider account, you can use your phone line and a modem to connect to it. If your computer '
                  'is connected to a local area network (LAN), you can gain access to the Internet over the LAN.'), 43, 74, 410)
        p.at(text('How do you connect to the Internet?'), 43, 148)
        self.phone = p.at(radio('I connect through a _phone line and a modem'), 43, 172)
        self.lan = p.at(radio('I connect through a _local area network (LAN)', self.phone), 43, 200)
        self.lan.set_active(True)
        self.phone.set_sensitive(modem())

        p = self.interior('lan', 'Local area network Internet configuration', '')
        p.at(text('Select the method you would like to use to configure your proxy settings.  If you are unsure of which option to select, choose '
                  'automatic discovery or contact your network administrator.'), 43, 70, 412)
        f = Gtk.Frame(label='Automatic Configuration'); p.at(f, 43, 124, 357, 112)
        self.auto = p.at(Gtk.CheckButton.new_with_mnemonic('_Automatic discovery of proxy server [recommended]'), 64, 142)
        self.script = p.at(Gtk.CheckButton.new_with_mnemonic('Use automatic configuration _script'), 64, 168)
        self.laddr = Gtk.Label.new_with_mnemonic('Add_ress:'); p.at(self.laddr, 84, 202)
        self.url = p.at(Gtk.Entry(activates_default=True, text=v[PX + 'autoconfig_url'] or ''), 143, 198, 195, 21)
        self.laddr.set_mnemonic_widget(self.url)
        self.manual = p.at(Gtk.CheckButton.new_with_mnemonic('_Manual Proxy Server'), 43, 252)
        t = v[PX + 'type']
        self.auto.set_active(bool(last.get('auto') if mine else t == 4))
        self.script.set_active(bool(last.get('script') if mine else t == 2))
        self.manual.set_active(bool(last.get('proxy') if mine else t == 1))
        for w in (self.script, self.manual):
            w.connect('toggled', self.update)
        self.url.connect('changed', self.update)

        p = self.interior('proxy', 'Local area network Internet configuration', '')
        p.at(text('Type the name of the proxy server you want to use. Typically, all Internet services are accessed through the same proxy server. '
                  'To enter different proxy information for each service, clear the check box.'), 43, 68, 412)
        for x, s in ((43, 'Type'), (92, 'Proxy to use'), (286, 'Port')):
            p.at(text(s), x, 122)
        self.px = {}
        keep = {'ftp': last.get('ftp', ('', '')), 'gopher': last.get('gopher', ('', ''))}
        for k, (n, s) in enumerate(ROWS):
            y = 138 + 24 * k
            l = Gtk.Label.new_with_mnemonic(s); p.at(l, 43, y + 4)
            h, port = keep.get(n) or (v[PX + n] or '', v[PX + n + '_port'] or '') if n in keep else (v[PX + n] or '', v[PX + n + '_port'] or '')
            a = p.at(Gtk.Entry(activates_default=True, text=str(h)), 92, y, 184, 21); l.set_mnemonic_widget(a)
            p.at(text(':'), 279, y + 4)
            b = p.at(Gtk.Entry(activates_default=True, text=str(port or ''), max_length=5), 286, y, 48, 21)
            self.px[n] = (a, b)
        self.same = p.at(Gtk.CheckButton.new_with_mnemonic('_Use the same proxy server for all protocols'), 43, 264)
        self.same.set_active(bool(v[PX + 'share_proxy_settings']) or not (v[PX + 'ssl'] or v[PX + 'socks']))
        self.same.connect('toggled', self.share)
        for e in self.px['http']:
            e.connect('changed', self.share)
        self.share()

        p = self.interior('except', 'Local area network Internet configuration', '')
        p.at(text('Type the Internet addresses for which you do not want to use a proxy server.  You can type partial or whole addresses.'), 43, 70, 412)
        l = Gtk.Label.new_with_mnemonic('Do not use a proxy server for these _addresses:'); p.at(l, 43, 112)
        self.exc = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR, accepts_tab=False)
        sw = Gtk.ScrolledWindow(shadow_type=Gtk.ShadowType.IN); sw.add(self.exc); p.at(sw, 43, 130, 412, 68); l.set_mnemonic_widget(self.exc)
        nop = v[PX + 'no_proxies_on'] or ''
        kept = last.get('exceptions', '')
        own = LAN.exceptions_to_firefox(kept, '<local>' in nop)[0] == nop
        self.exc.get_buffer().set_text(kept if own else '; '.join(x.strip() for x in nop.split(',') if x.strip() and x.strip() != '<local>'))
        p.at(text('Use semicolons (;) to separate entries.'), 43, 202)
        self.local = p.at(Gtk.CheckButton.new_with_mnemonic('Do not use a proxy server for _local (intranet) addresses'), 43, 224)
        self.local.set_active('<local>' in nop)

        p = self.interior('mail', 'Set Up Your Internet Mail Account', '')
        p.at(text('An Internet mail program is installed on your computer. Internet mail allows you to send and receive e-mail messages.\n\n'
                  'To successfully set up your Internet mail account, you must have already signed up for an e-mail account with an Internet service '
                  'provider and obtained important connection information. If you are missing any information that the wizard asks you to provide, '
                  'contact your Internet service provider.'), 43, 70, 412)
        p.at(text('Do you want to set up an Internet mail account now?'), 43, 186)
        self.yes = p.at(radio('_Yes'), 43, 208); self.no = p.at(radio('N_o', self.yes), 43, 230)
        self.no.set_active(True)

        p = self.exterior('finish', 'Completing the Internet Connection Wizard')
        p.at(text('You have successfully completed the Internet Connection wizard.\nYour computer is now configured to connect to your Internet '
                  'account.'), 174, 60, 306)
        p.at(text('After you close this wizard, you can connect to the Internet at any time by double-clicking the Internet Explorer icon on your '
                  'desktop.'), 174, 116, 270)
        self.go = p.at(Gtk.CheckButton.new_with_mnemonic('_To connect to the Internet immediately, select this box and then click Finish.'), 174, 172, 312)
        lb = self.go.get_child(); lb.set_line_wrap(True); lb.set_max_width_chars(1); lb.set_size_request(290, 28); lb.set_xalign(0)
        self.go.set_active(True)
        p.at(text('To close the wizard, click Finish'), 174, 246)

    def share(self, *_):
        on = self.same.get_active()
        for n, (a, b) in self.px.items():
            if n != 'http':
                for w, src in ((a, self.px['http'][0]), (b, self.px['http'][1])):
                    w.set_sensitive(not on)
                    if on:
                        w.set_text('' if n == 'socks' else src.get_text())

    def ready(self, n):
        if n == 'lan':
            for w in (self.laddr, self.url):
                w.set_sensitive(self.script.get_active())
            return not self.script.get_active() or self.url.get_text().strip()
        return True

    def entered(self, n):
        return {'welcome': self.start[2], 'how': self.lan if self.lan.get_active() else self.phone, 'lan': self.auto,
                'proxy': self.px['http'][0], 'except': self.exc, 'mail': self.no if self.no.get_active() else self.yes}.get(n)

    def warn(self, s):
        message(self, s, Gtk.MessageType.WARNING)

    def next_page(self, n):
        if n == 'welcome':
            return 'how'
        if n == 'how':
            if self.phone.get_active():
                spawn(['paneless-cpl2', 'netwizard'])
                self.destroy()
                return None
            return 'lan'
        if n == 'lan':
            if self.script.get_active() and not re.match(r'(https?|file)://.', self.url.get_text().strip()):
                self.warn('Type the address of the configuration script. It begins with http://, https:// or file://.')
                return None
            return 'proxy' if self.manual.get_active() else 'mail'
        if n == 'proxy':
            given = {k: a.get_text().strip() for k, (a, _b) in self.px.items()}
            if not any(given[k] for k in ('http', 'ssl', 'socks')):
                self.warn('You must specify a proxy server to use. Enter a valid server name.')
                return None
            for k in ('http', 'ssl', 'socks'):
                if given[k] and not LAN.split_proxy(given[k], self.port(k)):
                    self.warn('You must specify a proxy server to use. Enter a valid server name.')
                    self.px[k][0].grab_focus()
                    return None
            return 'except'
        if n == 'except':
            return 'mail'
        if n == 'mail':
            return 'finish'
        self.finish()
        return None

    def port(self, k):
        t = self.px[k][1].get_text().strip()
        return t if t.isdigit() else ''

    def finish(self):
        auto, script, manual = (w.get_active() for w in (self.auto, self.script, self.manual))
        new, same = {}, self.same.get_active()
        b = self.exc.get_buffer()
        exc = b.get_text(b.get_start_iter(), b.get_end_iter(), False).strip()
        if script:
            new[PX + 'autoconfig_url'] = self.url.get_text().strip()
        if manual:
            value, bad = LAN.exceptions_to_firefox(exc, self.local.get_active())
            if bad:
                self.warn('The browser cannot use these exceptions, so it will use the proxy server for them:\n%s' % '; '.join(bad))
            got = {k: LAN.split_proxy(self.px[k][0].get_text(), self.port(k), 1080 if k == 'socks' else 80) if self.px[k][0].get_text().strip()
                   else None for k in ('http', 'ssl', 'socks')}
            if same:
                got['ssl'], got['socks'] = got['http'], None
            for k, hp in got.items():
                new[PX + k], new[PX + k + '_port'] = hp or (None, None)
            new[PX + 'share_proxy_settings'], new[PX + 'no_proxies_on'] = same, value
        kind = 2 if script else 1 if manual else 4 if auto else None
        new[PX + 'type'] = kind
        if self.br.set(new):
            self.warn('An error occurred while configuring your Internet account. ')
            return
        self.st.put(lan={'type': kind if kind is not None else S.dflt_of(PX + 'type'), 'auto': auto, 'script': script, 'proxy': manual,
                         'ftp': [e.get_text().strip() for e in self.px['ftp']], 'gopher': [e.get_text().strip() for e in self.px['gopher']],
                         'exceptions': exc})
        if self.yes.get_active():
            spawn(['paneless-outlook-express'])              # it asks for the account itself while there is none
        if self.go.get_active():
            spawn(['firefox'] if online() else ['paneless-connect-wizard', '--network'])
        self.destroy()

    def on_cancel(self):
        if self.page == 'finish' or ask(self, 'The Internet Connection wizard has not finished setting up your Internet connection.\n\n'
                                        'Are you sure you want to close the wizard?', YES_NO, Gtk.MessageType.QUESTION):
            self.destroy()
