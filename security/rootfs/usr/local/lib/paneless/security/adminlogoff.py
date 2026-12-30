"""Unlock Computer with the name of an administrator: "This will log off the current user." (msgina.dll 1528).

The logon screen has no rights of its own and gets none here. It asks systemd-logind to end the session, logind asks polkit
(org.freedesktop.login1.manage: the password of an administrator, Ubuntu's own rule), and for this one question the logon screen is
polkit's agent and hands on the password that the administrator has just typed. Whatever goes wrong, the session stays, locked."""
import grp
import os
import pwd
import subprocess

import gi
gi.require_version("Polkit", "1.0")
gi.require_version("PolkitAgent", "1.0")
from gi.repository import Gio, GLib, Polkit, PolkitAgent  # noqa: E402

PATH, WAIT = "/org/paneless/Logon/AuthenticationAgent", 30
XML = """<node><interface name="org.freedesktop.PolicyKit1.AuthenticationAgent">
<method name="BeginAuthentication"><arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="a{ss}" direction="in"/>
<arg type="s" direction="in"/><arg type="a(sa{sv})" direction="in"/></method>
<method name="CancelAuthentication"><arg type="s" direction="in"/></method></interface></node>"""
AUTHORITY = ("org.freedesktop.PolicyKit1", "/org/freedesktop/PolicyKit1/Authority", "org.freedesktop.PolicyKit1.Authority")


def is_admin(user):
    """may this user change the computer? The same groups as polkit's own rule for administrators"""
    try:
        gid = pwd.getpwnam(user).pw_gid
        groups = set(os.getgrouplist(user, gid))
    except KeyError:
        return False
    for name in ("sudo", "admin"):
        try:
            if grp.getgrnam(name).gr_gid in groups:
                return True
        except KeyError:
            pass
    return False


def sessions(user):
    """the graphical sessions of a user at this computer's own screen"""
    def run(*a):
        return subprocess.run(["loginctl", *a], capture_output=True, text=True, timeout=5).stdout
    out = []
    for line in run("list-sessions", "--no-legend").splitlines():
        sid = line.split()[0] if line.split() else ""
        p = dict(kv.split("=", 1) for kv in run("show-session", sid, "-p", "Name", "-p", "Class", "-p", "Type", "-p", "Seat").splitlines() if "=" in kv) if sid else {}
        if p.get("Name") == user and p.get("Class") == "user" and p.get("Type") in ("x11", "wayland") and p.get("Seat") == "seat0":
            out.append(sid)
    return out


class LogOff:
    """ends the sessions of `owner` with the password of `admin`; done(True or False) once"""

    def __init__(self, owner, admin, password, done):
        self.owner, self.admin, self.password, self.done = owner, admin, password, done
        self.bus, self.reg, self.session, self.left = Gio.bus_get_sync(Gio.BusType.SYSTEM, None), 0, None, 0
        try:
            self.ids = sessions(owner)
            if not self.ids:
                raise RuntimeError("no session")
            me = Polkit.UnixSession.new_for_process_sync(os.getpid(), None)
            self.subject = ("unix-session", {"session-id": GLib.Variant("s", me.get_session_id())})
            self.reg = self.bus.register_object(PATH, Gio.DBusNodeInfo.new_for_xml(XML).interfaces[0], self.call, None, None)
            self.polkit("RegisterAuthenticationAgent", GLib.Variant("((sa{sv})ss)", (self.subject, "en_US.UTF-8", PATH)))
            self.next()
        except Exception as e:                           # noqa: BLE001
            print("paneless-greeter: log off: %s: %s" % (type(e).__name__, e), flush=True)
            GLib.idle_add(self.end, False)

    def polkit(self, method, args):
        self.bus.call_sync(*AUTHORITY, method, args, None, Gio.DBusCallFlags.NONE, 5000, None)

    def next(self):
        self.bus.call("org.freedesktop.login1", "/org/freedesktop/login1", "org.freedesktop.login1.Manager", "TerminateSession",
                      GLib.Variant("(s)", (self.ids[0],)), None, Gio.DBusCallFlags.ALLOW_INTERACTIVE_AUTHORIZATION, 60000, None, self.asked)

    def asked(self, bus, res):
        try:
            bus.call_finish(res)
        except GLib.Error as e:
            print("paneless-greeter: log off: %s" % e.message, flush=True)
            return self.end(False)
        self.ids.pop(0)
        if self.ids:
            return self.next()
        self.left = WAIT * 2
        GLib.timeout_add(500, self.gone)

    def gone(self):
        """logind has begun; the programs of the session end now"""
        self.left -= 1
        if sessions(self.owner) and self.left > 0:
            return True
        self.end(self.left > 0)
        return False

    def call(self, _bus, _sender, _path, _iface, method, params, invocation):
        if method != "BeginAuthentication":
            if self.session is not None:
                self.session.cancel()
            return invocation.return_value(None)
        action, _m, _i, _d, cookie, ids = params.unpack()
        uid = pwd.getpwnam(self.admin).pw_uid
        mine = [i for k, i in ids if k == "unix-user" and i.get("uid") == uid]
        if action != "org.freedesktop.login1.manage" or not mine or self.password is None:
            return invocation.return_dbus_error("org.freedesktop.PolicyKit1.Error.Failed", "not for this question")
        password, self.password = self.password, None         # once
        s = self.session = PolkitAgent.Session.new(Polkit.UnixUser.new(uid), cookie)

        def request(_s, _prompt, _echo):
            nonlocal password
            s.response(password or "")
            password = None

        def completed(_s, ok):
            self.session = None
            if ok:
                invocation.return_value(None)
            else:
                invocation.return_dbus_error("org.freedesktop.PolicyKit1.Error.Failed", "refused")
        s.connect("request", request)
        s.connect("completed", completed)
        s.initiate()
        return None

    def end(self, ok):
        done, self.done, self.password = self.done, None, None
        try:                                             # nothing of this stays: neither the agent nor polkit's memory of the answer
            if self.reg:
                self.polkit("RevokeTemporaryAuthorizations", GLib.Variant("((sa{sv}))", (self.subject,)))
                self.polkit("UnregisterAuthenticationAgent", GLib.Variant("((sa{sv})s)", (self.subject, PATH)))
                self.bus.unregister_object(self.reg)
        except GLib.Error as e:
            print("paneless-greeter: log off: %s" % e.message, flush=True)
        self.reg = 0
        if done:
            done(ok)
        return False
