"""Log On to Windows and Unlock Computer on a member of a domain: "Log on to:" with the domain, the domains it trusts and "(this computer)",
user@domain and DOMAIN\\user, and what Winlogon says when the domain refuses, is not there or is only remembered.

paneless-greeter-lockaware.py calls install(): without a domain that changes nothing at all. Whatever fails in here leaves the box as it
is for an account of this computer, and such a logon never waits for the network: its name goes to LightDM untouched."""
import os
import re
import sys
import threading
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import w2kdomain  # noqa: E402

# msgina.dll
HERE = '%s (this computer)'                                                                                         # 1821
CACHED = ('Windows cannot connect to a server to confirm you logon settings.  You have been logged on using previously stored account '
          'information.  If you changed you account information since you last logged on to this computer, those changes will not be '
          'reflected in this session.')                                                                             # 1588, as it is there
AWAY = 'The system cannot log you on now because the domain %s is not available.'                                   # 1506
LIMIT = 90                                       # seconds; a logon with cached account information took up to 59 when nothing at all answered
RESTRICTED = 'Unable to log you on because of an account restriction.'                                              # 1522
OTHER = 'The system can not log you on due to the following error:\n\n%s\n\nPlease try again or consult your system administrator.'   # 1523
LOCKED_OUT = 'Unable to log you on because your account has been locked out, please contact your administrator.'     # 1603
DISABLED = 'Your account has been disabled.  Please see your system administrator.'                                 # 1532
EXPIRED = 'Your account has expired.  Please see your system administrator.'                                         # 1584
HOURS = 'Your account has time restrictions that prevent you from logging on at this time.  Please try again later.'       # 1530
SAID = ((r'account is disabled', DISABLED),
        (r'account has expired', EXPIRED),
        (r'not allowed to logon at this time', HOURS),
        (r'not allowed to logon from this workstation',
         'Your account is configured to prevent you from using this computer.  Please try another computer.'),      # 1531
        (r'invalid trust account', 'The system cannot log you on to this domain because the system\'s computer account in its primary '
         'domain is missing or the password on that account is incorrect.'),                                        # 1544
        (r'due time differences', OTHER % w2kdomain.ERRORS[1398]),
        (r'no (primary )?domain controllers? (found|available)|no logon servers', AWAY))


def refused(name, password, messages):
    """-> the sentence for a refused logon to the domain, None: the usual one about name and password. May take seconds."""
    said = '\n'.join(m for m in messages or () if m).lower()
    dom = w2kdomain.split(name)[0]
    if 'account has been locked' in said:            # Kerberos has one word for all of these: ask again in the older way
        return {0xC0000072: DISABLED, 0xC0000193: EXPIRED, 0xC000006F: HOURS}.get(w2kdomain.reason(name, password), LOCKED_OUT)
    for pattern, text in SAID:
        if re.search(pattern, said):
            return text % dom if '%s' in text else text
    return None if w2kdomain.reachable() else AWAY % dom


def wrap(backend, chosen):
    """The logon screen's own way to PAM, with the name that the system knows. chosen() -> the domain in the box, '' for this computer.
    Afterwards backend.domain_says is the sentence for a refused logon, backend.cached tells of a logon without a domain controller."""
    from gi.repository import GLib
    login, start = backend.login, backend.start_session
    prompt = getattr(backend, '_on_prompt', None)
    try:
        moved = bool(prompt and backend.g.disconnect_by_func(prompt))
    except Exception:                             # stays as it was: only a forced change of the password suffers
        traceback.print_exc()
        moved = False
    if moved:
        # winbind asks for the new password and for its confirmation at once. LightDM's library counts the answers that it waits for while it
        # hands the questions over: an answer from within the signal ends the count too early, and the change fails.
        def later(g, text, kind):
            GLib.idle_add(lambda: g.get_in_authentication() and prompt(g, text, kind) and False)
        backend.g.connect('show-prompt', later)
    backend.account, backend.domain_says, backend.cached = '', None, False

    def log_in(user, password, cb, *more):
        backend.domain_says, backend.cached = None, False
        dom = chosen()
        if not dom and '\\' not in user and '@' not in user:                                 # an account of this computer: nobody else is asked
            backend.account = user
            return login(user, password, cb, *more)

        def look():
            name, away = user, False
            try:
                name = w2kdomain.account(user, dom)
                away = (w2kdomain.is_domain(name) or '@' in name) and w2kdomain.absent(name)
            except Exception:
                traceback.print_exc()

            def go():
                backend.account = name
                if away:
                    backend.domain_says = AWAY % (w2kdomain.split(name)[0] or name.rpartition('@')[2])
                    cb(False, [])
                elif w2kdomain.is_domain(name) or '@' in name:
                    far(name, password, cb, *more)
                else:
                    login(name, password, cb, *more)
                return False
            GLib.idle_add(go)
        threading.Thread(target=look, daemon=True).start()

    def far(name, password, cb, *more):
        over = []

        def late():
            """whatever happens in the network, the box comes back to those who have an account of this computer"""
            if over or getattr(getattr(box, 'box', None), 'd', None):                       # done, or the user is typing a new password
                return not over
            print('paneless-greeter: no answer about a domain account, given up', file=sys.stderr)
            backend.cancel()
            over.append(True)
            backend.domain_says = AWAY % (w2kdomain.split(name)[0] or name.rpartition('@')[2])
            cb(False, [])
            return False
        GLib.timeout_add_seconds(LIMIT, late)

        def done(ok, messages):
            if over:
                return
            over.append(True)
            if ok or messages is None:
                backend.cached = bool(ok and any('using cached credentials' in m for m in messages or ()))
                return cb(ok, messages)

            def work():
                try:
                    text = refused(name, password, messages)
                except Exception:
                    traceback.print_exc()
                    text = None

                def tell():
                    backend.domain_says = text
                    cb(False, [])
                    return False
                GLib.idle_add(tell)
            threading.Thread(target=work, daemon=True).start()
        return login(name, password, done, *more)

    box = backend.new_password                    # "User must change password at next logon": why the domain did not take the new one
    if box is not None:
        import expiredpw
        finished, usual = box.finished, expiredpw.BADOLD

        def told(ok, then, said=(), *more):
            """LightDM asks PAM to be silent, so the reason for a refusal does not come with it: the domain is asked once more, by the same
            change. Should it take the password this time, that is what was wanted: the user logs on with the new one."""
            dlg = getattr(box, 'box', None)
            if ok or not dlg or not getattr(dlg, 'd', None) or not w2kdomain.is_domain(backend.account):
                return finish(ok, then, said, *more)
            words = backend.account, dlg.e_old.get_text(), dlg.e_new.get_text()

            def work():
                try:
                    status = w2kdomain.change_password(*words)[0]
                except Exception:
                    traceback.print_exc()
                    status = 'failed'
                GLib.idle_add(lambda: finish(status == 'ok', then, said, *more, text=status[5:] if status.startswith('says:') else None) and False)
            threading.Thread(target=work, daemon=True).start()

        def finish(ok, then, said, *more, text=None):
            expiredpw.BADOLD = text or usual
            rules = getattr(expiredpw, 'acctpolicy', None)
            kept = (rules.why_not, rules.refusal) if rules else None
            if text and rules:                    # the box stays open for another try
                rules.why_not, rules.refusal = (lambda _t: text), (lambda *_a: text)
            try:
                return finished(ok, then, *((said,) + more if said or more else ()))
            finally:
                if rules:
                    rules.why_not, rules.refusal = kept
        box.finished = told

    def begin(user, session):
        return start(backend.account or user, session)
    backend.login, backend.start_session = log_in, begin


class Choice:
    """What the "Log on to:" list holds: the domain, those it trusts (asked for in the background), this computer"""
    def __init__(self, now=''):
        self.names = [w2kdomain.member()['domain'], '']
        self.now = now if now in self.names else ''
        self.wanted = now

    def texts(self):
        return [n or HERE % w2kdomain.computer() for n in self.names]

    def index(self):
        return self.names.index(self.now)

    def pick(self, i):
        self.now = self.wanted = self.names[i]

    def complete(self, then):
        from gi.repository import GLib

        def work():
            found = w2kdomain.domains()

            def tell():
                if len(found) > 1:
                    self.names = found + ['']
                    self.now = self.wanted if self.wanted in self.names else self.now
                    then()
                return False
            GLib.idle_add(tell)
        threading.Thread(target=work, daemon=True).start()


def install(greeter, lockscreen):
    """greeter: the module paneless-greeter.py, lockscreen: security/lockscreen.py"""
    if not w2kdomain.member():
        return
    G, Gtk = greeter.Greeter, greeter.Gtk

    def grey(combo, cr):
        """a list that cannot be used now, like the boxes above it"""
        if not combo.is_sensitive():
            cr.set_source_rgb(*greeter.FACE)
            cr.rectangle(2, 2, combo.w - 20, combo.h - 4)
            cr.fill()
            text = combo.create_pango_layout(combo.items[combo.sel])
            cr.set_source_rgb(*greeter.SHADOW)
            cr.move_to(5, 15 - text.get_baseline() / greeter.Pango.SCALE)
            greeter.PangoCairo.show_layout(cr, text)
        return False

    class Greeter(G):
        def __init__(self, backend, conf, *more, **other):
            try:                                                # group policy wins over what was chosen here, for as long as this computer is a member
                p = w2kdomain.policy()
                for key, name, turned in (('hide_last', 'remember-last-user', True), ('no_cad', 'require-ctrl-alt-del', True), ('shutdown', 'show-shutdown', False)):
                    if key in p:
                        conf[name] = 'yes' if bool(p[key]) != turned else 'no'
                if p.get('message'):
                    greeter.MESSAGE = w2kdomain.MESSAGE
            except Exception:
                traceback.print_exc()
            G.__init__(self, backend, conf, *more, **other)

        def build_logon(self):
            G.build_logon(self)
            self.choice = None
            try:
                self._log_on_to()
            except Exception:
                traceback.print_exc()

        def _log_on_to(self):
            """msgina.dll 1500: 27 pixels lower than the password; what stands below moves down"""
            dom, name = w2kdomain.split(self.username.get_text())
            choice, d = Choice(dom if name else w2kdomain.member()['domain']), self.logon
            combo = greeter.W2KCombo(self, choice.texts(), 243, 21)
            combo.connect_after('draw', grey)
            combo.set_active(choice.index())
            combo.on_changed = choice.pick
            self.to_label = d.label('_Log on to:', 12, 199, mnemonic_for=combo)
            d.put(combo, 87, 184)
            d.move(self.dialup, 87, 214)
            d.focus_order.insert(d.focus_order.index(self.dialup), combo)
            self.username.set_text(name)

            def full():
                combo.items = choice.texts()
                combo.set_active(choice.index())
            choice.complete(full)
            wrap(self.backend, lambda: choice.now)
            self.combo_to, self.choice = combo, choice
            self.username.connect('changed', lambda *_: self._own_domain())
            self._place_options()

        def _own_domain(self):
            """user@domain says it all: the list is grey then"""
            self.combo_to.set_sensitive('@' not in self.username.get_text())

        def _place_options(self):
            y = 246 if self.expanded else 191
            for b, x in ((self.btn_ok, 86), (self.btn_cancel, 167), (self.btn_shutdown, 248), (self.btn_options, 329)):
                self.logon.move(b, x, y)
            self.logon.set_height(283 if self.expanded else 228)
            for w in (self.combo_to, self.to_label):
                w.set_visible(self.expanded)

        def toggle_options(self):
            if self.choice:
                self.combo_to.close_popup()
            G.toggle_options(self)
            if self.choice:
                self._place_options()

        def _set_logon_busy(self, busy):
            G._set_logon_busy(self, busy)
            if self.choice:
                self.combo_to.set_sensitive(not busy and '@' not in self.username.get_text())

        def _save_last_user(self, user):
            G._save_last_user(self, self.backend.account if self.choice and self.backend.account else user)

        def on_login_result(self, ok, messages):
            text = self.backend.domain_says if self.choice and not ok else None
            if ok and self.choice and self.backend.cached:
                self._set_logon_busy(False)
                self.message_box('Logon Message', CACHED, 'warning', lambda: G.on_login_result(self, ok, messages))
            elif text:
                self._set_logon_busy(False)

                def after():
                    self.password.set_text('')
                    self.password.grab_focus()
                self.message_box('Logon Message', text, 'warning', after)
            else:
                G.on_login_result(self, ok, messages)

    L, usual = lockscreen.LockScreen, lockscreen.TXT_FAILED

    class LockScreen(L):
        choice = None

        def who(self):
            dom, name = w2kdomain.shown(self.user)
            return '%s\\%s (%s)' % (dom, name, self.fullname) if self.fullname else '%s\\%s' % (dom, name)

        def show_unlock(self):
            if self.choice is None:
                self.choice = Choice(w2kdomain.split(self.user)[0])
                wrap(self.backend, lambda: self.choice.now)
            L.show_unlock(self)
            self.e_user.set_text(w2kdomain.split(self.user)[1])
            self.e_pass.grab_focus()

        def on_options(self):
            """msgina.dll 1950 with its third row: the owner's domain can only be left when an administrator of another one unlocks"""
            d = self.unlock_dlg
            more = not getattr(d, 'expanded', False)
            if more and not getattr(self, 'to', None) or getattr(self, 'to_of', None) is not d:
                d.label(lambda: '&Log on to:' if d.expanded else '', 74, 219, mnemonic=True)
                self.to, self.to_of = Gtk.ComboBoxText(), d
                for t in self.choice.texts():
                    self.to.append_text(t)
                self.to.set_active(self.choice.index())
                self.to.connect('changed', lambda c: self.choice.pick(c.get_active()))
                self.to.set_size_request(190, 21)
                d.put(self.to, 140 + d.OX, 216 + d.OY)
                self.e_user.connect('changed', lambda e: self.to.set_sensitive('@' not in e.get_text()))
                self.to.set_sensitive('@' not in self.e_user.get_text())
            d.expanded = more
            for h in ('ch', 'H'):
                setattr(d, h, getattr(d, h) + (27 if more else -27))
            d.set_size_request(d.W, d.H)
            for b in (self.b_ok, self.b_cancel, self.b_opt):
                d.move(b, b.get_parent().child_get_property(b, 'x'), 225 + (27 if more else 0) + d.OY)
            self.b_opt.set_label('_Options <<' if more else '_Options >>')
            self.b_opt.set_use_underline(True)
            d.show_all()
            self.to.set_visible(more)
            d.queue_draw()
            self.layer.move(d, self.mx + (self.mw - d.W) // 2, self.my + (self.mh - d.H) // 2)

        def failed(self, *text):
            lockscreen.TXT_FAILED = self.backend.domain_says or usual
            L.failed(self, *(() if self.backend.domain_says else text))
    greeter.Greeter, lockscreen.LockScreen = Greeter, LockScreen
