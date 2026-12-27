"""NetMeeting's dialogs, all from its own templates."""
import glob
import os
import sqlite3
import time

from . import store
from .store import clean
from .ui import CANCEL, OK, Gdk, GLib, Gtk, Pango, S, ask, nm_dialog, small, tell, w2kdlg

AUTO, NETWORK, DIRECTORY, PHONE = "9018", "9019", "9020", "9021"


def using(page, cid, gateway):
    page.combo(cid, [(AUTO, S(9018)), (NETWORK, S(9019)), (DIRECTORY, S(9020))] + ([(PHONE, S(9021))]), AUTO)


# ---------------------------------------------------------------- Call > New Call
def place_a_call(app, address="", secure=None):
    d = nm_dialog(app.win, 1400, custom={1402: lambda _c: Gtk.ComboBoxText.new_with_entry()})
    p, s = d.page, app.set
    p.w[1011].set_line_wrap(True)
    p.move_ctrl(1402, h=21)                                             # the template's height is that of the open list
    p.sensitive(2000, True)
    for h in s["history"]:
        p.w[1402].append_text(h)
    e = p.w[1402].get_child()
    e.connect("changed", lambda _e: p.sensitive(1, bool(e.get_text().strip())))
    e.set_text(address)
    e.set_max_length(200)
    e.set_activates_default(True)
    using(p, 1403, s["gateway_on"])
    p.check(2000, s["secure_out"] if secure is None else secure)
    if app.phone.secure_now() is not None:                             # everybody in a meeting talks the same way
        p.check(2000, app.phone.secure_now())
        p.sensitive(2000, False)
    b = p.w[1406]
    b.set_image(Gtk.Image.new_from_surface(small("conf-175", 9)))
    b.set_always_show_image(True)
    b.set_tooltip_text(S(9010))

    def find():
        got = find_someone(app, d)
        if got:
            e.set_text(got[0])
    p.click(1406, find)
    d.show_all()
    e.grab_focus()
    while d.run() == OK:
        kind, text = p.w[1403].get_active_id(), e.get_text().strip()
        if kind == DIRECTORY:
            tell(d, S(950))                                             # Microsoft's directory servers are gone
            continue
        err = app.place(text, p.check(2000), kind == PHONE, d)
        if err:
            tell(d, S(err, text))
            e.grab_focus()
            continue
        break
    d.destroy()


# ---------------------------------------------------------------- Call > Directory: Find Someone
def address_book():
    """[(first name, last name, e-mail)] of the Windows Address Book (Outlook Express keeps it), only read"""
    out = []
    for f in glob.glob(os.path.expanduser("~/.thunderbird/*/abook*.sqlite")):
        try:
            c = sqlite3.connect("file:%s?mode=ro&immutable=1" % f.replace("?", "%3f").replace("#", "%23"), uri=True, timeout=1)
            cards = {}
            for card, k, v in c.execute("select card,name,value from properties where name in ('FirstName','LastName','DisplayName','PrimaryEmail') limit 20000"):
                cards.setdefault(card, {})[k] = clean(v or "")
            c.close()
            out += [(x.get("FirstName") or ("" if x.get("LastName") else x.get("DisplayName", "")), x.get("LastName", ""), x["PrimaryEmail"]) for x in cards.values() if x.get("PrimaryEmail")]
        except sqlite3.Error:
            pass
    return sorted(out, key=lambda r: (r[0] + r[1]).lower())


def find_someone(app, parent=None):
    """(address, secure) that was chosen, or None"""
    d = Gtk.Dialog(title=S(9010), transient_for=parent or app.win, modal=True)
    d.set_icon_name("ment2k-netmeeting")
    d.set_default_size(500, 330)
    d.connect("realize", lambda w: w.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.RESIZE | Gdk.WMFunction.CLOSE))
    d.connect("show", lambda w: w.get_action_area().hide())
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    box.set_border_width(8)
    box.get_style_context().add_class("w2k-mssans")
    d.get_content_area().pack_start(box, True, True, 0)
    w2kdlg()
    top = Gtk.Box(spacing=6)
    lab = Gtk.Label.new_with_mnemonic(S(9011).replace("&", "_"))
    cb = Gtk.ComboBoxText()
    for i, t in (("net", S(61758)), ("speed", S(9009)), ("hist", S(9005)), ("wab", S(9006))):
        cb.append(i, t)
    lab.set_mnemonic_widget(cb)
    top.pack_start(lab, False, False, 0)
    top.pack_start(cb, True, True, 0)
    box.pack_start(top, False, False, 0)
    row = Gtk.Box(spacing=6)
    lab = Gtk.Label.new_with_mnemonic(S(9015).replace("&", "_"))
    e = Gtk.Entry()
    e.set_max_length(200)
    e.set_activates_default(True)
    lab.set_mnemonic_widget(e)
    row.pack_start(lab, False, False, 0)
    row.pack_start(e, True, True, 0)
    box.pack_start(row, False, False, 0)
    hold = Gtk.ScrolledWindow(shadow_type=Gtk.ShadowType.IN)
    box.pack_start(hold, True, True, 0)
    secure = Gtk.CheckButton.new_with_mnemonic(S(9017).replace("&", "_"))
    secure.set_active(app.phone.secure_now() if app.phone.secure_now() is not None else app.set["secure_out"])
    secure.set_sensitive(app.phone.secure_now() is None)
    box.pack_start(secure, False, False, 0)
    end = Gtk.Box(spacing=6, halign=Gtk.Align.END)
    call, close = Gtk.Button(label=S(9012)), Gtk.Button(label=S(9013))
    for b, r in ((call, OK), (close, CANCEL)):
        b.get_style_context().add_class("ment2k-button")
        b.set_size_request(75, 23)
        b.set_can_default(True)
        b.connect("clicked", lambda _b, r=r: d.response(r))
        end.pack_start(b, False, False, 0)
    box.pack_start(end, False, False, 0)
    st = {"tv": None}

    def rows(kind):
        if kind == "speed":
            return (9002, 9003), [(x["name"], x["address"], x["address"]) for x in store.speed_dials()], 7
        if kind == "hist":
            what = {1402: S(1402), 1403: S(1403), 1404: S(1404)}
            return (9002, 74, 9047), [(r["name"] + (" (%d times)" % r["n"] if r.get("n", 1) > 1 else ""), what.get(r["what"], ""), time.strftime("%m/%d/%Y %I:%M %p", time.localtime(r["when"])), r["address"]) for r in app.log_.rows], 10
        if kind == "wab":
            return (9043, 9042, 9044), [r + (r[2],) for r in address_book()], 5
        return (9042, 9043, 9044, 9045, 9046), [], 9

    def show(*_):
        kind = cb.get_active_id()
        heads, data, icon = rows(kind)
        if hold.get_child():
            hold.remove(hold.get_child())
        m = Gtk.ListStore(*[str] * (len(heads) + 1))
        for r in data:
            m.append(r)
        tv = st["tv"] = Gtk.TreeView(model=m)
        tv.set_search_column(0)
        for i, h in enumerate(heads):
            c = Gtk.TreeViewColumn(S(h).rstrip(":"))
            if i == 0:
                pr = Gtk.CellRendererPixbuf(surface=small("conf-175", icon))
                c.pack_start(pr, False)
            tr = Gtk.CellRendererText()
            c.pack_start(tr, True)
            c.add_attribute(tr, "text", i)
            c.set_resizable(True)
            c.set_sort_column_id(i)
            c.set_min_width(90)
            tv.append_column(c)
        tv.get_selection().connect("changed", picked)
        tv.connect("row-activated", lambda *_: d.response(OK))
        tv.connect("button-press-event", menu)
        tv.connect("popup-menu", lambda t: menu(t, None))
        hold.add(tv)
        hold.show_all()
        e.set_text("")
        call.set_sensitive(False)
        if kind == "net" and d.get_mapped():
            GLib.idle_add(lambda: tell(d, S(950)) and False)

    def picked(sel):
        m, it = sel.get_selected()
        if it:
            e.set_text(m[it][-1])
            call.set_sensitive(True)

    def menu(tv, ev):
        if ev is not None:
            if ev.button != 3:
                return False
            at = tv.get_path_at_pos(int(ev.x), int(ev.y))
            if not at:
                return True
            tv.set_cursor(at[0])
        m, it = tv.get_selection().get_selected()
        if not it:
            return True
        kind, adr, name = cb.get_active_id(), m[it][-1], m[it][0]
        mn = Gtk.Menu()

        def add(t, fn, on=True):
            i = Gtk.MenuItem.new_with_mnemonic(t.replace("&", "_"))
            i.set_sensitive(on)
            i.connect("activate", lambda *_: fn())
            mn.append(i)

        def delete():
            if kind == "speed":
                x = next((x for x in store.speed_dials() if x["address"] == adr and x["name"] == name), None)
                if x:
                    os.remove(x["path"])
            show()
        add("&Call", lambda: d.response(OK))
        mn.append(Gtk.SeparatorMenuItem())
        add(S(4104), lambda: store.add_speed_dial(name, adr), kind != "speed")
        add(S(4103), delete, kind == "speed")
        mn.show_all()
        mn.attach_to_widget(tv)
        mn.popup_at_pointer(ev) if ev else mn.popup_at_widget(tv, Gdk.Gravity.CENTER, Gdk.Gravity.NORTH_WEST, None)
        return True
    e.connect("changed", lambda *_: call.set_sensitive(bool(e.get_text().strip())))
    cb.connect("changed", show)
    cb.set_active_id("speed" if store.speed_dials() else "hist")
    d.set_default(call)
    d.show_all()
    cb.grab_focus()
    out = (e.get_text().strip(), secure.get_active()) if d.run() == OK and e.get_text().strip() else None
    d.destroy()
    return out


# ---------------------------------------------------------------- meetings
TOOL_ID = {1205: "share", 1206: "wb", 1207: "chat", 1208: "ft"}


def host_meeting(app):
    d = nm_dialog(app.win, 20129)
    p, m = d.page, app.set["meeting"]
    p.text(1177, m.get("name") or S(420))
    p.w[1177].set_max_length(64)
    p.w[1061].set_max_length(64)
    p.w[1061].set_visibility(False)
    p.check(1202, m.get("secure", app.set["secure_out"]))
    p.check(1062, m.get("in", False))
    p.check(1063, m.get("out", False))
    for i, t in TOOL_ID.items():
        p.check(i, m.get("tools", {}).get(t, False))
    d.show_all()
    if d.run() == OK:
        m = {"name": clean(p.text(1177)) or S(420), "secure": p.check(1202), "in": p.check(1062), "out": p.check(1063), "tools": {t: p.check(i) for i, t in TOOL_ID.items()}}
        pw = p.w[1061].get_text()
        app.set["meeting"] = m                                          # the password is not kept
        app.set.save()
        app.phone.host(m["name"], pw, m["secure"], m["in"], m["out"], m["tools"])
        app.refresh()
    d.destroy()


def meeting_properties(app):
    d = nm_dialog(app.win, 143)
    p, c = d.page, app.phone.conf
    m, host = c.props or {"name": S(420), "secure": bool(app.phone.secure_now()), "in": False, "out": False, "tools": {}}, app.phone.is_host()
    p.text(1177, m["name"])
    p.sensitive(1202, m["secure"])
    p.text(1062, S(22) if not host else p.text(1062))
    p.text(1063, S(23) if not host else p.text(1063))
    p.text(1064, S(21) if not host else p.text(1064))
    p.sensitive(1062, m["in"])
    p.sensitive(1063, m["out"])
    p.sensitive(1064, any(m["tools"].values()))
    for i, t in TOOL_ID.items():
        p.sensitive(i, bool(m["tools"].get(t)))
    d.show_all()
    d.run()
    d.destroy()


def meeting_password(app, name, again):
    """the password for a meeting, or None"""
    d = nm_dialog(app.win, 101)
    d.get_style_context().add_class("ment2k-no-letter-keys")
    p = d.page
    p.text(1002, name)
    p.sensitive(1, False)
    p.w[1000].connect("changed", lambda e: p.sensitive(1, bool(e.get_text())))
    d.show_all()
    p.w[1000].grab_focus()
    if again:
        tell(d, "The password is not correct. Please try again.")
    out = p.w[1000].get_text() if d.run() == OK else None
    d.destroy()
    return out


def cert_text(app, call, alone=False):
    """what is known in a secure call: that nobody can read along, and the number of the called computer's certificate, which both sides can compare; no
    name is proven"""
    more = "NetMeeting shows it on that computer under Tools, Options, Security." if alone else "Both computers show the same number: to be sure that nobody is between you, read it to each other."
    return "Issued to: NetMeeting (%s)\nIssued by: NetMeeting Certificate (privacy only)\nNumber: %s\n%s\n\nThe call is encrypted. No name is proven by this certificate. %s" % (
        call.address if call.out else "this computer", store.number(call.print), S(446).strip(), more)


def rds_logon(app, call, again):
    """dialog 113 when we call a computer with Remote Desktop Sharing. It has a password of its own: name and domain have no meaning here."""
    d = nm_dialog(app.win, 113)
    d.get_style_context().add_class("ment2k-no-letter-keys")
    p = d.page
    for w in p.get_children():
        if isinstance(w, Gtk.Label) and w._w2k_rect[1] < 20:
            w.set_text("Type the Remote Desktop Sharing password of that computer. The password itself is not sent.")
    for i in (1013, 1014):
        p.sensitive(i, False)
    p.w[1015].get_buffer().set_text(cert_text(app, call, True))
    p.sensitive(1, False)
    p.w[1000].connect("changed", lambda e: p.sensitive(1, bool(e.get_text())))
    d.show_all()
    p.w[1000].grab_focus()
    if again:
        tell(d, "The password is not correct. Please try again.")
    out = p.w[1000].get_text() if d.run() == OK else None
    d.destroy()
    return out


def cert_text(app, call, alone=False):
    """what is known in a secure call: that nobody can read along, and the number of the called computer's certificate, which both sides can compare; no
    name is proven"""
    more = "NetMeeting shows it on that computer under Tools, Options, Security." if alone else "Both computers show the same number: to be sure that nobody is between you, read it to each other."
    return "Issued to: NetMeeting (%s)\nIssued by: NetMeeting Certificate (privacy only)\nNumber: %s\n%s\n\nThe call is encrypted. No name is proven by this certificate. %s" % (
        call.address if call.out else "this computer", store.number(call.print), S(446).strip(), more)


def rds_logon(app, call, again):
    """dialog 113 when we call a computer with Remote Desktop Sharing. It has a password of its own: name and domain have no meaning here."""
    d = nm_dialog(app.win, 113)
    d.get_style_context().add_class("ment2k-no-letter-keys")
    p = d.page
    for w in p.get_children():
        if isinstance(w, Gtk.Label) and w._w2k_rect[1] < 20:
            w.set_text("Type the Remote Desktop Sharing password of that computer. The password itself is not sent.")
    for i in (1013, 1014):
        p.sensitive(i, False)
    p.w[1015].get_buffer().set_text(cert_text(app, call, True))
    p.sensitive(1, False)
    p.w[1000].connect("changed", lambda e: p.sensitive(1, bool(e.get_text())))
    d.show_all()
    p.w[1000].grab_focus()
    if known and known != call.print:
        if not ask(d, S(301), "The certificate of %s is not the one it had when you last connected. Somebody could be between you and that computer, or NetMeeting was set up again there.\n\n"
                   "The number is now %s.\n\nDo you want to continue?" % (call.address, store.number(call.print)), "_Yes", "_No"):
            d.destroy()
            return None
    if again:
        tell(d, "The password is not correct. Please try again.")
    out = p.w[1000].get_text() if d.run() == OK else None
    d.destroy()
    return out


# ---------------------------------------------------------------- somebody calls
class Ring:
    """Accept, Ignore, Details. Neither Enter nor Esc of a window that was just used answers: it opens without the focus."""

    def __init__(self, app, call, joining):
        self.app, self.call = app, call
        text = Gtk.TextView(editable=False, cursor_visible=False, wrap_mode=Gtk.WrapMode.WORD)

        def cert(_c):                                                   # not visible in the template until Details is clicked
            sw = Gtk.ScrolledWindow(shadow_type=Gtk.ShadowType.IN)
            sw.add(text)
            return sw
        page = self.page = w2kdlg().DlgPage("conf", 183 if call.secure else 151, custom={1008: cert})
        w = self.win = Gtk.Window(title=w2kdlg().load("conf", 151)[0][2])
        w.set_icon_name("ment2k-netmeeting")
        w.set_resizable(False)
        w.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        w.set_keep_above(True)
        w.set_focus_on_map(False)
        w.set_position(Gtk.WindowPosition.CENTER)
        w.get_style_context().add_class("ment2k-no-letter-keys")
        w.add(page)
        w.connect("realize", lambda x: x.get_window().set_functions(Gdk.WMFunction.MOVE | Gdk.WMFunction.CLOSE))
        w.connect("delete-event", lambda *_: self.answer(False) or True)
        page.text(1051, S(304 if joining else 300, call.name))
        page.w[1051].set_ellipsize(Pango.EllipsizeMode.END)
        page.click(1, lambda: self.answer(True))
        page.click(2, lambda: self.answer(False))
        if call.secure:                                                 # only then there is something to show (the help says so, too)
            page.hide(1008)
            page.move_ctrl(1008, y=page.outer[1008]._w2k_rect[1] + 24)
            page.click(1533, self.details)
            text.get_buffer().set_text("Name: %s\nAddress: %s\n\n%s" % (call.name, call.address, cert_text(app, call)))
        else:                                                           # as wide as its text
            t = min(420, max(12, page.create_pango_layout(page.w[1051].get_text()).get_pixel_size()[0]) + 6)
            page.move_ctrl(1051, w=t)
            for i in (1, 2):
                page.move_ctrl(i, x=page.outer[i]._w2k_rect[0] + t - 12)
            page.dw += (t - 12) * 2 // 3
            page.set_size_request(page.get_size_request()[0] + t - 12, page.get_size_request()[1])
        self.open, self.player = False, None
        w.show_all()
        try:
            self.player = app.media_mod.Player("/usr/share/ment2k/media/ringin.wav", app.set["spk"], False, lambda _f: self.again())
        except GLib.Error:
            pass
        self.timer = 0

    def again(self):
        """rings every four seconds"""
        self.player = None

        def play():
            self.timer = 0
            if self.win:
                self.player = self.app.media_mod.Player("/usr/share/ment2k/media/ringin.wav", self.app.set["spk"], False, lambda f: None if f else self.again())
            return False
        self.timer = GLib.timeout_add(2500, play)

    def details(self):
        p, self.open = self.page, not self.open
        p.w[1533].set_label("<< _Details" if self.open else "_Details >>")
        p.w[1533].set_use_underline(True)
        if self.open:
            p.outer[1008].set_no_show_all(False)
            p.outer[1008].show_all()
        else:
            p.outer[1008].hide()
        p.make_lower(-(120 if self.open else 0))
        self.win.resize(1, 1)

    def close(self):
        if self.win:
            w, self.win = self.win, None
            if self.player:
                self.player.stop()
            if self.timer:
                GLib.source_remove(self.timer)
            w.destroy()

    def answer(self, yes):
        if self.win:
            self.close()
            self.app.answer(self.call, yes)


# ---------------------------------------------------------------- SpeedDial, a person's properties
def create_speeddial(app, address="", name=""):
    d = nm_dialog(app.win, 163)
    p = d.page
    p.text(1060, address)
    p.w[1060].set_max_length(128)
    p.w[1060].set_activates_default(True)
    using(p, 1059, app.set["gateway_on"])
    d.show_all()
    while d.run() == OK:
        a = p.text(1060).strip()
        from .phone import address as parse
        err = parse(a)[3] if p.w[1059].get_active_id() != PHONE else 0
        if err:
            tell(d, S(err))
            continue
        if p.check(1035):
            where = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DESKTOP) or os.path.expanduser("~/Desktop")
            try:
                store.add_speed_dial(name or a, a, where)
                tell(d, S(1110), "info")
            except OSError:
                tell(d, S(1111))
        else:
            store.add_speed_dial(name or a, a)
        break
    d.destroy()


def person_properties(app, i, info):
    """General and Security of somebody in the meeting"""
    m = w2kdlg()
    from cplbase import Sheet
    sh = Sheet("%s Properties" % info["name"], "ment2k-netmeeting", parent=app.win)
    call = next((p.call for p in app.phone.parties.values() if p.id == i), None)
    a = m.DlgPage("conf", 144)
    a.icon(1001, "conf-2-32")
    a.text(1013, info["name"])
    av = next((p for p in app.phone.parties.values() if p.id == i and p.av), None)
    rows = [(71, info["email"]), (1094, info["location"]), (79, info["comments"]), (76, call.address if call else S(205)),
            (78, av.audio[2].upper() if av and av.audio else "None"), (77, av.video[2].upper() if av and av.video else "None"),
            (81, app.share_state(i)), (83, info["ver"] or S(205))]
    if i == app.phone.conf.id:
        rows[3] = (76, ", ".join(app.own_ip()))
    for k, (n, t) in enumerate(rows):
        a.text(1163 + k, S(n))
        a.text(1005 + k, t)
        a.w[1005 + k].set_ellipsize(3)
        a.w[1005 + k].set_selectable(False)
    m.add_page(sh, a)
    b = m.DlgPage("conf", 158)
    b.text(1013, info["name"])
    b.w[1184].get_buffer().set_text(cert_text(app, call) if call and call.secure else "This is not a secure call. Nothing that is sent in it is encrypted: sound, pictures, messages, files and shared programs can be read on the way.")
    m.add_page(sh, b)
    m.fit_sheet(sh)
    sh.show_all()
    sh.cancel.hide()
    sh.apply.hide()


def about(app):
    d = nm_dialog(app.win, 152)
    p = d.page
    for w in p.get_children():
        if isinstance(w, Gtk.Label) and ("DataBeam" in w.get_text() or "Copyright" in w.get_text()):
            w.set_text("This program is a work of its own with the look of the original.\nCalls: SIP and RTP." if "DataBeam" in w.get_text() else "Part of Windows 2000 for this computer.\nFree software (GPL-3.0-or-later).")
    p.text(1052, "Version 3.01")
    p.text(1141, "")
    p.text(1018, "\n".join(app.own_ip()[:2]) or "None")
    d.show_all()
    d.run()
    d.destroy()


# ---------------------------------------------------------------- Tools > Options
class Options:
    def __init__(self, app, tab=0):
        self.app, self.s = app, app.set
        m = self.m = w2kdlg()
        from cplbase import Sheet
        opt = self

        class Own(Sheet):
            def on_ok(self):
                opt.ok()
        sh = self.sh = Own(S(20001), "ment2k-netmeeting", parent=app.win)
        self.g, self.sec, self.a, self.v = (m.DlgPage("conf", n) for n in (194, 107, 20107, 20123))
        self.fresh = {}
        self.general(), self.security(), self.audio(), self.video()
        for p in (self.g, self.sec, self.a, self.v):
            m.add_page(sh, p)
        m.fit_sheet(sh)
        sh.show_all()
        sh.apply.hide()                                                  # NetMeeting's sheet has OK and Cancel
        sh.notebook.set_current_page(tab)

    def general(self):
        p, s = self.g, self.s
        for i, k in {1045: "first", 1047: "last", 1046: "email", 1048: "location", 1050: "comments"}.items():
            p.text(i, s[k])
            p.w[i].set_max_length(64 if k != "comments" else 128)
        p.w[1055].append_text(S(61758))
        p.w[1055].get_child().set_text(s["server"])
        p.check(1054, s["unlisted"])
        p.check(1065, s["logon"])
        p.check(1021, s["background"])
        p.check(1080, s["tray"])

        def back(b):
            if b.get_active():
                if store.rds().get("on"):
                    if not ask(self.sh, S(301), S(20077)):
                        return b.set_active(False)
                    self.fresh["rds_off"] = True
                p.check(1080, True)
            p.sensitive(1080, not b.get_active())
        p.w[1021].connect("toggled", back)
        p.sensitive(1080, not s["background"])
        p.click(1020, self.bandwidth)
        p.click(1053, self.advanced)

    def bandwidth(self):
        from .wizard import SPEED
        d = nm_dialog(self.sh, 193)
        p = d.page
        now = self.fresh.get("speed", self.s["speed"])
        p.check(next(i for i, v in SPEED.items() if v == now), True)
        d.show_all()
        if d.run() == OK:
            self.fresh["speed"] = next(v for i, v in SPEED.items() if p.check(i))
        d.destroy()

    def advanced(self):
        """A gatekeeper is H.323's directory: nothing in Ubuntu speaks H.323, so that half stays grey. The gateway is a SIP gateway."""
        d = nm_dialog(self.sh, 20126)
        p, s = d.page, self.s
        for i in (2105, 1007, 2106, 1003, 2111, 2110, 1002, 1006, 1013):
            p.sensitive(i, False)
        p.outer[2105].set_tooltip_text("Gatekeepers belong to the H.323 telephone network. This computer has no program for it.")
        p.check(1001, self.fresh.get("gateway_on", s["gateway_on"]))
        p.text(2104, self.fresh.get("gateway", s["gateway"]))
        p.w[2104].set_max_length(128)

        def on(*_):
            for i in (1005, 2104):
                p.sensitive(i, p.check(1001))
        p.w[1001].connect("toggled", on)
        d.show_all()
        on()
        while d.run() == OK:
            from .phone import address as parse
            g = p.text(2104).strip()
            if p.check(1001) and parse(g)[3]:
                tell(d, S(20037))
                continue
            self.fresh.update(gateway_on=p.check(1001), gateway=g)
            break
        d.destroy()

    def security(self):
        p, s = self.sec, self.s
        p.check(1190, s["secure_in"])
        p.check(1191, s["secure_out"])
        for i in (1204, 1198):
            p.sensitive(i, False)
        p.outer[1204].set_tooltip_text(S(184).split("\n")[0])
        p.w[1008].get_buffer().set_text("Issued to: NetMeeting\nIssued by: NetMeeting Certificate (privacy only)\nNumber: %s%s\n\nSecure calls carry data only: messages, files, the Whiteboard and "
                                        "shared programs are encrypted. Calls with sound and pictures are not." % (store.number(self.app.phone.net.print), S(446)))

    def audio(self):
        p, s = self.a, self.s
        for i, k in {1033: "duplex", 1067: "agc", 1068: "automix", 1186: "lowlat"}.items():
            p.check(i, s[k])
        p.check(1079 if s["silence_auto"] else 1078, True)
        t = p.w[1077]
        t.set_range(0, 100)
        t.set_increments(5, 10)
        t.set_value(s["silence"])
        p.w[1078].connect("toggled", lambda b: p.sensitive(1077, b.get_active()))
        p.sensitive(1077, not s["silence_auto"])
        for i in (1033, 1067, 1068, 1186):
            p.sensitive(i, bool(self.app.media_mod.devices("sinks")))
        p.click(1066, self.tuning)
        p.click(1090, self.compression)

    def tuning(self):
        if self.app.phone.in_call():
            return tell(self.sh, S(20035))
        from .wizard import audio_wizard
        audio_wizard(self.sh, self.s)

    def compression(self):
        d = nm_dialog(self.sh, 20122)
        p, s = d.page, self.s
        names = (("opus", "Opus, 48 kHz"), ("g722", "G.722, 16 kHz, 64 kbit/s"), ("pcmu", "CCITT u-Law, 8 kHz, 64 kbit/s"), ("pcma", "CCITT A-Law, 8 kHz, 64 kbit/s"))
        p.combo(1196, names, self.fresh.get("codec", s["codec"]))
        p.check(1138, self.fresh.get("codec_manual", s["codec_manual"]))

        def on(*_):
            for i in (1139, 1196):
                p.sensitive(i, p.check(1138))
        p.w[1138].connect("toggled", on)
        d.show_all()
        on()
        if d.run() == OK:
            self.fresh.update(codec=p.w[1196].get_active_id(), codec_manual=p.check(1138))
        d.destroy()

    def video(self):
        p, s = self.v, self.s
        p.check(1107, s["send_video"])
        p.check(1108, s["recv_video"])
        p.check((1115, 1116, 1117)[s["size"]], True)
        t = p.w[1119]
        t.set_range(0, 100)
        t.set_increments(25, 25)
        t.set_value(s["quality"])
        cams = self.cams = self.app.media_mod.cameras()
        p.combo(1092, [n for _d, n in cams], s["camera"] or None)
        if cams and p.w[1092].get_active() < 0:
            p.w[1092].set_active(0)
        for i in (1092, 1107, 1014, 1115, 1116, 1117):
            p.sensitive(i, bool(cams))
        p.check(1014, s["mirror"])

        def dev():
            return next((d for d, n in cams if n == p.w[1092].get_active_text()), None)
        if cams:
            from ..camera import controls_dialog, format_dialog
            p.click(1111, lambda: controls_dialog(self.sh, dev()))
            p.click(1112, lambda: format_dialog(self.sh, dev()))

    def ok(self):
        if self.save():
            self.sh.destroy()

    def save(self):
        from .wizard import check_person
        s, g, v = self.s, self.g, self.v
        if not check_person(self.sh, g.text(1045), g.text(1047), g.text(1046)):
            self.sh.notebook.set_current_page(0)
            return False
        if g.check(1065) and not g.text(1055).strip():
            tell(self.sh, S(20040))
            return False
        old = dict(s)
        for i, k in {1045: "first", 1047: "last", 1046: "email", 1048: "location", 1050: "comments"}.items():
            s[k] = g.text(i).strip()
        s.update(server=clean(g.text(1055), 128), unlisted=g.check(1054), logon=g.check(1065), background=g.check(1021), tray=g.check(1080), secure_in=self.sec.check(1190), secure_out=self.sec.check(1191),
                 duplex=self.a.check(1033), agc=self.a.check(1067), automix=self.a.check(1068), lowlat=self.a.check(1186), silence_auto=self.a.check(1079), silence=int(self.a.w[1077].get_value()),
                 send_video=v.check(1107), recv_video=v.check(1108), size=next(i for i, c in enumerate((1115, 1116, 1117)) if v.check(c)), quality=int(v.w[1119].get_value()),
                 mirror=v.check(1014), camera=v.w[1092].get_active_text() or s["camera"])
        if self.fresh.pop("rds_off", False):
            store.save_rds(dict(store.rds(), on=False))
        s.update(self.fresh)
        s.save()
        self.app.options_changed(old)
        if self.app.phone.in_call() and any(old[k] != s[k] for k in ("codec", "codec_manual", "speed", "duplex", "lowlat", "first", "last")):
            tell(self.sh, S(282), "info")
        return True
