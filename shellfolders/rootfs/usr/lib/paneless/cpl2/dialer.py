"""Connecting a VPN, broadband or direct connection, with the windows of rasdlg.dll itself: Connect (dialog 116 with picture 100), Connecting (113),
the error window (111, which dials again by itself), "Your credentials have failed ..." (498) and Connection Complete (106).

NetworkManager makes the connection; what the progress window says comes from what pppd and pptp write while they work. Error numbers and texts are
those of mprmsg.dll. What was read from rasdlg.dll: the text of 111 is "what it was doing, empty line, Error N: text" and the window grows or
shrinks with it; "Redial = 60" counts down while attempts are left and is plain "Redial" afterwards; a wrong password never dials again
by itself but asks (498).

"Automatic" (netcfg_w.chm, "Data encryption": "L2TP, and its associated IPSec encryption, will be attempted first, then PPTP") needs a preshared key or
a certificate for its first attempt; without one it goes on to PPTP at once, as Windows 2000 does without a computer certificate.  The errors
786 to 793 of IPSec come from what strongSwan writes."""
import re
import socket
import subprocess
import sys
import time

from cplbase import Gtk, Gdk, GLib, message, dry_spawn, surface, fill, SHADOW, WINDOW
import netconns as nc
from w2kdlg import S, dialog, mnemonic, mx, my

sys.path.append('/usr/local/lib/paneless/tray')
import trayconf  # noqa: E402

SAVED = '*' * 12
USER, PASSWORD, SAVE, PICTURE, DIAL, CANCEL, PROPERTIES, HELP = 1104, 1103, 1101, 1100, 1590, 1591, 1107, 1592
TIMES = ((3, 483), (5, 487), (10, 475), (30, 482), (60, 477), (120, 480), (300, 486), (600, 474))     # seconds, string of rasdlg.dll

# what pppd, its PPPoE plugin and pptp write -> number in mprmsg.dll; the first one counts
FAILED = ((r'authentication failed|Login incorrect|Access denied|E=691', 691), (r'E=648', 648), (r'E=647', 647), (r'E=649', 649),
          (r'MPPE (required|disabled)', 742), (r'Timeout waiting for PAD|Unable to complete PPPoE', 678), (r'LCP: timeout sending', 718),
          (r'[Nn]o network protocols running|Could not determine .* IP address', 733), (r'No response to \d+ echo-requests', 721))
GOES = ((r'Outgoing call established', 428), (r'authentication succeeded', 426), (r'^local +IP address', 438))
# the same for L2TP: strongSwan (IPSec) and xl2tpd; pppd's lines stay as above
SECURITY = ((r'Connection closed .*\(No available IP address', 676), (r'NO_PROPOSAL_CHOSEN|no (acceptable|matching) proposal|no proposal found', 788),
            (r'no trusted .*public key|no issuer certificate|signature validation failed|certificate .*(expired|not valid|rejected)', 790),
            (r'AUTHENTICATION_FAILED|INVALID_ID_INFORMATION|ID_PROT response .*could not|no shared key found|constraint check failed', 787),
            (r'(HASH|INFORMATIONAL|message) .*(verification|parsing) failed|INVALID_HASH|PAYLOAD_MALFORMED|INVALID_KE|integrity check failed|'
             r'could not decrypt|ignoring? .*unprotected INFORMATIONAL', 789),
            (r'giving up after \d+ retransmits|peer not responding|establishing IKE_SA failed, peer not responding', 792),
            (r'no private key found|loading .*(certificate|private key).* failed', 786), (r'charon has died|IPsec connection failed|failed to start charon', 791),
            (r'Maximum retries exceeded for tunnel|Host name lookup failed|Unable to connect to', 678))
# NetworkManager's own reason, when nothing was written
REASONS = {3: 628, 5: 738, 6: 678, 7: 711, 8: 711, 9: 691, 10: 691, 11: 623, 12: 769, 13: 608, 14: 608}


def option(uuid, name, default):
    """Options page of the connection's Properties: redials (attempts), wait (seconds), progress, prompt"""
    key = 'dial.%s:%s' % (name, uuid)
    return trayconf.get(key, default) if isinstance(default, bool) else trayconf.number(key, default)


def put_option(uuid, name, value):
    trayconf.put('dial.%s:%s' % (name, uuid), value)


class Log:
    """follows what pppd and pptp write (administrators may read it; for others it stays silent)"""

    def __init__(self, cb):
        self.cb, self.rest = cb, b''
        try:
            self.p = subprocess.Popen(['journalctl', '-q', '-f', '-n', 'all', '--since=@%.3f' % time.time(), '-o', 'cat', '_COMM=pppd', '_COMM=pptp', '_COMM=charon', '_COMM=xl2tpd',
                                       '_COMM=nm-l2tp-service', '_COMM=starter', '_COMM=ipsec'], stdin=subprocess.DEVNULL,
                                      stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0)
        except OSError:
            self.p = self.watch = None
            return
        self.watch = GLib.io_add_watch(self.p.stdout.fileno(), GLib.PRIORITY_DEFAULT, GLib.IOCondition.IN | GLib.IOCondition.HUP, self.read)

    def read(self, _fd, _cond):
        data = self.p.stdout.read(65536)
        if not data:
            self.watch = None
            return False
        *lines, self.rest = (self.rest + data).split(b'\n')
        for line in lines:
            self.cb(line.decode('utf-8', 'replace'))
        return True

    def close(self):
        if self.watch:
            GLib.source_remove(self.watch)
        if self.p:
            self.p.terminate()
            self.p.wait()
            self.p.stdout.close()
        self.p = self.watch = None


def window(number, name, custom=None):
    d = dialog(None, 'rasdlg', str(number), custom=custom)
    d.set_title(d.page.title.replace('%1', name))
    d.set_icon_name('paneless-conn-dial')
    d.set_position(Gtk.WindowPosition.CENTER)
    d.set_modal(False)
    return d


def default_button(d, cid):
    b = d.page.w[cid]
    b.set_can_default(True)
    d.set_default(b)


class Dialer:
    def __init__(self, nm, c):
        self.nm, self.c = nm, c
        self.user, self.pw, self.save, self.kept = c.user, '', c.needs_login and c.flags == nc.SYSTEM, True
        self.win = self.agent = self.stop = self.log = None
        self.active, self.busy, self.error, self.doing, self.tick = '', False, 0, '', 0
        self.left = option(c.uuid, 'redials', 3)
        self.way, self.late, self.look = '', 0, 0               # way: how it is being dialled now, 'l2tp', 'pptp' or '' for the other kinds

    def begin(self):
        if option(self.c.uuid, 'prompt', True) or self.c.needs_login and not (self.save and self.c.user):
            self.ask()
        else:
            self.start()

    def quit(self):
        self.close()
        Gtk.main_quit()

    def close(self):
        if self.tick:
            GLib.source_remove(self.tick)
            self.tick = 0
        if self.win:
            self.win.destroy()
            self.win = None

    def show(self, d):
        self.close()
        self.win = d
        d.show_all()

    # ---- Connect
    def ask(self):
        c, login = self.c, self.c.needs_login

        def picture(_c):
            a, art = Gtk.DrawingArea(), surface('rasdlg-100')

            def draw(_w, cr):                         # SS_SUNKEN: one pixel round the picture
                fill(cr, 0, 0, 321, 138, WINDOW)
                fill(cr, 0, 0, 320, 137, SHADOW)
                cr.set_source_surface(art, 1, 1)
                cr.rectangle(1, 1, 319, 136)
                cr.fill()
            a.connect('draw', draw)
            return a
        d = window(116, c.name, {PICTURE: picture})
        p = d.page
        p.move_ctrl(PICTURE, w=321, h=138)           # SS_BITMAP: as large as the picture and its edge
        p.text(DIAL, mnemonic(S('rasdlg', 514, '&Connect')))
        p.text(USER, c.user)
        p.w[PASSWORD].set_input_purpose(Gtk.InputPurpose.PASSWORD)
        p.check(SAVE, self.save)
        if self.save:
            p.text(PASSWORD, SAVED)
        for i in (1413, USER, 1112, PASSWORD, SAVE):
            p.sensitive(i, login)
        p.sensitive(HELP, False)
        p.click(DIAL, lambda: self.go(p, USER, PASSWORD, SAVE))
        p.click(CANCEL, self.quit)
        p.click(PROPERTIES, lambda: dry_spawn(['paneless-cpl2', 'netprops', c.uuid]))
        for i in (USER, PASSWORD):
            p.w[i].set_activates_default(True)
        default_button(d, DIAL)
        d.connect('response', lambda *_: self.quit())
        self.show(d)
        p.w[DIAL if not login or c.user and self.save else PASSWORD if c.user else USER].grab_focus()
        if not p.w[USER].is_focus():
            p.w[USER].select_region(0, 0)

    def go(self, p, user, password, save):
        c = self.c = self.nm.find(self.c.uuid) or self.c            # Properties may have changed it meanwhile
        if c.needs_login:
            name = p.text(user).strip()
            if not name:
                message(self.win, 'You must type a user name before you can connect.', Gtk.MessageType.WARNING, title=self.win.get_title())
                p.w[user].grab_focus()
                return
            self.user, self.pw, self.save = name, p.text(password), p.check(save)
            self.kept = self.save and self.pw == SAVED and c.flags == nc.SYSTEM
            if self.pw == SAVED and c.flags == nc.SYSTEM and not self.save:
                self.pw = ''
        self.left = option(c.uuid, 'redials', 3)
        self.start()

    # ---- Connecting
    def start(self):
        c, user = self.c, self.user
        self.busy, self.error, self.active, self.heard, self.through = True, 0, '', False, False       # heard: IPSec had an answer
        self.doing = (S('rasdlg', 521, 'Connecting to %1...').replace('%1', c.host) if c.kind == 'vpn' else S('rasdlg', 433, 'Connecting over cable...')
                      if c.kind == 'direct' else S('rasdlg', 430, 'Connecting through %1...').replace('%1', c.device_text))
        self.way = 'l2tp' if c.service == nc.L2TP else ''
        self.close()
        if option(c.uuid, 'progress', True):
            d = window(113, c.name)
            d.connect('realize', lambda w: w.get_window().set_functions(Gdk.WMFunction.MOVE))       # no system menu, no X
            d.connect('response', lambda *_: self.cancel())
            d.page.text(1097, self.doing)
            self.show(d)
        self.log = Log(self.line)
        if self.way and not c.has_key:                # "Automatic" is PPTP then. With a key there is no way back to it: whoever holds
            if not c.auto:                            # IPSec's packets back would get the logon without IPSec around it
                self.fail(786)
                return
            self.way = 'pptp'
        if not c.needs_login or self.kept and user == c.user and not nc.weak(c):
            self.activate()
            return
        s = nc.with_login(c, user, '' if self.kept else self.pw, self.save)
        if self.kept:                                 # another user name (or better encryption) with the saved password: NetworkManager keeps the secret
            s.get('vpn', {}).pop('secrets', None); s.get('pppoe', {}).pop('password', None)

        def ready(err=''):
            if err:
                self.fail(err)
            elif self.save:
                self.activate()
            else:
                self.with_agent(c.uuid, self.pw, self.activate)
        if not self.save and user == c.user and c.flags == nc.NOT_SAVED and not nc.weak(c):
            ready()
        else:
            self.nm.update_keeping(c, s, ready)

    def with_agent(self, uuid, password, then):
        self.agent = nc.PasswordAgent(self.nm, uuid, password, lambda: self.fail(691))
        self.agent.register(lambda e: self.fail(e) if e else then())

    def by_pptp(self, start):
        """the PPTP attempt of an "Automatic" connection: start(function) hands over the profile"""
        c = self.nm.find(self.c.uuid) or self.c
        s = nc.pptp_part(c, self.user)
        uuid = s['connection']['uuid'].get_string()

        def go(password):
            if not self.busy:
                return
            if self.agent:
                self.agent.close()
            self.with_agent(uuid, password, lambda: start(s))
        if self.pw and self.pw != SAVED or not self.kept:
            go(self.pw)
        else:
            self.nm.secrets(c, lambda got, err: self.fail(err) if err else go(got.get('password', '')))

    def activate(self):
        def done(active, err):
            if not self.busy:                         # cancelled meanwhile
                active and self.nm.deactivate(active, lambda e: None)
                return
            if err:
                self.fail(err)
                return
            self.active = active
            if self.stop:
                self.stop()
            self.stop = self.nm.on_state(active, self.state)
            try:
                self.state(self.nm.prop(active, nc.NMI + '.Connection.Active', 'State'), 0)
            except GLib.Error:                        # it failed before we could look
                GLib.timeout_add(400, self.failed, 0)
        self.active = ''
        if self.way == 'pptp':
            self.by_pptp(lambda s: self.nm.activate_part(s, done))
        else:
            self.nm.activate(self.c, done)

    def say(self, text):
        self.doing = text
        if self.busy and self.win:
            self.win.page.text(1097, text)

    def line(self, t):
        if not self.busy:
            return
        if self.way == 'l2tp' and 'received packet: from' in t:
            self.heard = True
        if self.way == 'l2tp' and 'Connection established to' in t:      # xl2tpd: IPSec is behind us
            self.through = True
        if not self.error:
            self.error = next((n for r, n in FAILED + (SECURITY if self.way == 'l2tp' else ()) if re.search(r, t)), 0)
        if self.error == 676 and self.active:                         # xl2tpd would wait for its time limit
            self.nm.deactivate(self.active, lambda err: None)
            self.fail(676)
            return
        if self.error:
            return
        n = next((n for r, n in GOES if re.search(r, t)), 428 if self.c.kind == 'pppoe' and t.startswith('Connect: ') else 0)
        if n:
            self.say(S('rasdlg', n))
        elif t.startswith('Modem hangup') and self.way != 'l2tp' and self.c.kind == 'vpn' and self.doing.endswith(self.c.host + '...'):
            self.error = 678                          # nobody took the call

    def state(self, st, reason):
        if not self.busy:
            return
        if st == 2 and self.c.service == nc.WIREGUARD and not self.look:
            self.answer_from_there()
        elif st == 2 and not self.look:
            self.connected()
        elif st == 4:
            GLib.timeout_add(400, self.failed, reason)        # pppd's last words may still be on their way

    def connected(self):
        self.finish()
        self.close()
        complete(self.c)
        self.quit()

    def answer_from_there(self):
        """WireGuard counts as connected as soon as this computer is ready, whether anybody is there or not: a packet goes out, and only an answer
        (the other computer's part of the handshake) makes it a connection"""
        iface, till = self.c.settings['connection']['interface-name'].get_string(), time.monotonic() + 15
        peer = self.c.settings['wireguard']['peers'].unpack()[0]
        import ipaddress
        nets = [ipaddress.ip_network(a, strict=False) for a in peer.get('allowed-ips', [])]
        to = next((str(n[1] if n.num_addresses > 1 else n[0]) if n.prefixlen else '192.0.2.1' for n in nets if n.version == 4), None)

        def received():
            try:
                with open('/sys/class/net/%s/statistics/rx_bytes' % iface) as f:
                    return int(f.read())
            except (OSError, ValueError):
                return 0

        def check():
            if not self.busy:
                return False
            if received():
                self.look = 0
                self.connected()
            elif time.monotonic() > till:
                self.look = 0
                self.nm.deactivate(self.active, lambda err: None)
                self.fail(678)
            else:
                try:
                    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                        s.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, iface.encode())
                        to and s.sendto(b'', (to, 9))
                except OSError:
                    pass
                return True
            return False
        self.look = GLib.timeout_add(500, check)

    def failed(self, reason, last=False):
        if not self.busy:
            return False
        if not self.error and not last:
            GLib.timeout_add(1200, self.failed, reason, True)     # the journal can be slow to pass them on
            return False
        why = self.error or ((789 if self.heard else 792) if self.way == 'l2tp' and not self.through and reason in (0, 7, 8) else REASONS.get(reason, 628))
        self.fail(why)
        return False

    def finish(self):
        self.busy = False
        if self.stop:
            self.stop()
        if self.agent:
            self.agent.close()
        if self.log:
            self.log.close()
        self.stop = self.agent = self.log = None

    def cancel(self):
        if self.active:
            self.nm.deactivate(self.active, lambda err: None)
        self.look = 0
        self.finish()
        self.quit()

    # ---- it did not work
    def fail(self, why):
        """why: number of the error, or a text of the system's own"""
        if not self.busy:
            return
        self.finish()
        c = self.nm.find(self.c.uuid)                 # with what was saved
        if c is None:
            why = 623
        else:
            self.c = c
        if why == 691 and c.needs_login:
            self.again()
        else:
            self.sorry(why)

    def again(self):
        d = window(498, self.c.name)
        p = d.page
        p.text(1394, self.user)
        p.check(1391, self.save)
        p.w[1393].set_input_purpose(Gtk.InputPurpose.PASSWORD)
        for i in (1394, 1393):
            p.w[i].set_activates_default(True)

        def answer(_d, r):
            if r == Gtk.ResponseType.OK:
                self.go(p, 1394, 1393, 1391)
            else:
                self.quit()
        d.connect('response', answer)
        self.show(d)
        p.w[1393 if self.user else 1394].grab_focus()
        if self.user:
            p.w[1394].select_region(0, 0)

    def sorry(self, why):
        d = window(111, self.c.name)
        p = d.page
        p.w[1068].set_from_icon_name('dialog-warning', Gtk.IconSize.DIALOG)
        p.w[1068].set_pixel_size(32)
        p.hide(1069)                                  # More Info: only with its help file
        text = self.doing + '\n\n' + (S('rasdlg', 249, 'Error %1: %2').replace('%1', str(why)).replace('%2', S('mprmsg', why)) if isinstance(why, int) else why)
        p.text(1070, text)
        lay = p.w[1070].create_pango_layout(text)
        lay.set_width(mx(216) * 1024)
        more = lay.get_pixel_size()[1] - my(16)
        p.move_ctrl(1070, h=my(16) + more)
        for i in (1, 2, 1069):
            p.move_ctrl(i, y=p.outer[i]._w2k_rect[1] + more)
        p.make_lower(-more)
        wait = [option(self.c.uuid, 'wait', 60) if self.left > 0 and isinstance(why, int) else -1]
        redial = mnemonic(S('rasdlg', 407, '&Redial'))

        def label():
            p.text(1, redial if wait[0] < 0 else '%s = %d' % (redial, wait[0]))

        def second():
            wait[0] -= 1
            label()
            if wait[0] > 0:
                return True
            self.tick = 0
            d.response(Gtk.ResponseType.OK)
            return False

        def answer(_d, r):
            if r == Gtk.ResponseType.OK:
                self.left -= 1
                self.start()
            else:
                self.quit()
        label()
        d.connect('response', answer)
        self.show(d)
        p.w[1].grab_focus()
        if wait[0] >= 0:
            self.tick = GLib.timeout_add_seconds(1, second)


def complete(c):
    """Connection Complete, unless its box was ticked before"""
    if not trayconf.get('dial.complete'):
        return
    d = window(106, c.name)
    p = d.page
    p.text(1047, S('rasdlg', 209, "'%1' is now connected.").replace('%1', c.name))
    d.show_all()
    d.run()
    if p.check(1045):
        trayconf.put('dial.complete', False)
    d.destroy()
