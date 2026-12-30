#!/usr/bin/python3
"""Windows 2000 "Change Password" dialog (Windows Security > Change Password...).

Backed by the system's own `passwd` (PAM "passwd" stack: pam_unix + gnome-keyring), driven
through a pseudo-terminal, so no privileges, polkit or helper are involved: exactly what a
user could do in a terminal. Messages are the Win2K msgina texts.
"""
import errno
import json
import os
import pty
import re
import select
import subprocess
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import acctpolicy  # noqa: E402
import w2k  # noqa: E402
from w2k import Gdk, GLib, Gtk  # noqa: E402

MSG_CHANGED = "Your password has been changed."
MSG_MISMATCH = "The passwords you typed do not match.  Type the new password in both text boxes."
MSG_BADOLD = ("The user name or old password is incorrect.  Letters in passwords must be typed "
              "using the correct case.")
MSG_DENIED = "You do not have permission to change the password for this account."
MSG_FAILED = "Unable to change the password.  The password change failed."

RE_OLD = re.compile(r"(current|old|\(current\)|unix)[^\n:]*password[^\n:]*: *$", re.I)
RE_RETYPE = re.compile(r"(retype|re-enter|repeat|again|confirm)[^\n:]*password[^\n:]*: *$", re.I)
RE_NEW = re.compile(r"new[^\n:]*password[^\n:]*: *$", re.I)


def run_passwd(user, old, new, timeout=30):
    """Change `user`'s password with passwd(1) over a PTY.
    Returns (status, transcript) with status in ok|badold|policy|toonew|denied|failed."""
    me = os.environ.get("USER") or ""
    argv = ["passwd"] if user in ("", me) else ["passwd", user]
    pid, fd = pty.fork()
    if pid == 0:
        os.environ.update(LC_ALL="C", LANG="C", LANGUAGE="C")
        try:
            os.execvp(argv[0], argv)
        finally:
            os._exit(127)
    buf, transcript = "", ""
    sent_old = sent_new = sent_retype = 0
    status = None
    deadline = time.time() + timeout
    try:
        while time.time() < deadline:
            r, _, _ = select.select([fd], [], [], 0.5)
            if not r:
                continue
            try:
                data = os.read(fd, 1024)
            except OSError as e:
                if e.errno == errno.EIO:
                    break
                raise
            if not data:
                break
            s = data.decode(errors="replace")
            buf += s
            transcript += s
            tail = buf.rstrip("\r\n")[-120:] if buf.endswith((": ", ":")) else ""
            if not tail:
                continue
            if RE_RETYPE.search(tail):
                sent_retype += 1
                os.write(fd, (new + "\n").encode())
            elif RE_NEW.search(tail):
                sent_new += 1
                if sent_new > 1:        # PAM rejected the new password and asks again
                    status = "policy"
                    break
                os.write(fd, (new + "\n").encode())
            elif RE_OLD.search(tail):
                sent_old += 1
                if sent_old > 1:
                    status = "badold"
                    break
                os.write(fd, (old + "\n").encode())
            else:
                continue
            buf = ""
    finally:
        if status is not None:
            try:
                os.kill(pid, 9)
            except ProcessLookupError:
                pass
        try:
            _, ws = os.waitpid(pid, 0)
        except ChildProcessError:
            ws = 1
        os.close(fd)
    if status is None:
        code = os.waitstatus_to_exitcode(ws) if hasattr(os, "waitstatus_to_exitcode") else ws >> 8
        low = transcript.lower()
        if code == 0 and ("success" in low or "updated" in low or sent_retype):
            status = "ok"
        elif "wait longer" in low:
            status = "toonew"
        elif "may not view or modify" in low or "permission denied" in low or "only root" in low:
            status = "denied"
        elif ("authentication token manipulation" in low or "authentication failure" in low
              or "incorrect" in low) and not sent_new:
            status = "badold"
        elif ("bad password" in low or "too simple" in low or "too short" in low or "longer password" in low
              or "palindrome" in low or "too similar" in low or "unchanged" in low or "is the same" in low
              or "dictionary" in low or "were used" in low or acctpolicy.why_not(low)):
            status = "policy"
        elif "authentication token manipulation" in low:
            status = "badold"
        else:
            status = "failed"
    return status, transcript


def member():
    """w2kdomain on a member of a domain, else None"""
    try:
        sys.path.append("/usr/local/lib/paneless/domain")
        import w2kdomain
        return w2kdomain if w2kdomain.member() else None
    except ImportError:
        return None


def network_password(user, old, new):
    """Folders shared from this computer: Samba keeps a password of its own, which its owner can change the same way."""
    try:
        with open('/etc/samba/shares.json') as f:
            if user not in json.load(f)['accounts']:
                return
        subprocess.run(['smbpasswd', '-s'], input='%s\n%s\n%s\n' % (old, new, new), text=True, capture_output=True, timeout=20)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        pass                      # not running now: the account has to type its new password when something is shared again


class ChangePasswordDialog:
    """Client 416x273: banner, five label/field rows (27 px pitch), OK / Cancel."""

    def __init__(self, parent=None, user=None, on_close=None):
        self.user = user or os.environ.get("USER", "")
        self.on_close = on_close
        self.changed = False
        d = w2k.FixedDialog("Change Password", 416, 273, icon_file="msgina-keys", winlogon=True, parent=parent)
        d.set_keep_above(True)
        d.set_position(Gtk.WindowPosition.CENTER)
        d.banner()
        rows = [("&User name:", 92), ("&Log on to:", 119), ("&Old Password:", 146),
                ("&New Password:", 173), ("&Confirm New Password:", 200)]
        for s, y in rows:
            d.label(s, 11, y + 4, mnemonic=True)
        dom, name = w2k.domain_and_name(self.user)
        self.e_user = d.entry(136, 92, 242, text_=name)
        self.places = [w2k.computer_name()]
        if member():
            self.places = sorted({member().member()["domain"], dom} - {w2k.computer_name()}) + self.places
        self.c_domain = d.combo(136, 119, 242, [p if p != w2k.computer_name() or len(self.places) == 1 else p + " (this computer)"
                                                for p in self.places], self.places.index(dom))
        self.e_old = d.entry(136, 146, 242, password=True)
        self.e_new = d.entry(136, 173, 242, password=True)
        self.e_conf = d.entry(136, 200, 242, password=True)
        self.b_ok = d.button("OK", 250, 239, self.on_ok, default=True)
        self.b_cancel = d.button("Cancel", 331, 239, self.close)
        d.cancel_cb = self.close
        d.connect("delete-event", lambda *_: (self.close(), True)[1])
        d.connect("key-press-event", self._mnemonic)
        self.d = d
        d.present_keyboard()
        self.e_old.grab_focus()

    def _mnemonic(self, _w, ev):
        if ev.state & Gdk.ModifierType.MOD1_MASK:
            k = Gdk.keyval_to_lower(ev.keyval)
            target = {Gdk.KEY_u: self.e_user, Gdk.KEY_l: self.c_domain, Gdk.KEY_o: self.e_old,
                      Gdk.KEY_n: self.e_new, Gdk.KEY_c: self.e_conf}.get(k)
            if target:
                target.grab_focus()
                return True
        return False

    def close(self, *_):
        if self.d is None:
            return
        self.d.destroy()
        self.d = None
        if self.on_close:
            self.on_close(self.changed)

    def msg(self, text, icon, then=None):
        w2k.message_box(self.d, "Change Password", text, icon=icon,
                        on_done=lambda i: then and then())

    def on_ok(self):
        if self.e_new.get_text() != self.e_conf.get_text():
            def again():
                self.e_new.set_text("")
                self.e_conf.set_text("")
                self.e_new.grab_focus()
            self.msg(MSG_MISMATCH, "warning", again)
            return
        user, old, new = self.e_user.get_text().strip(), self.e_old.get_text(), self.e_new.get_text()
        domain = member()
        user = domain.account(user, self.places[self.c_domain.get_active()]) if domain else user
        self.d.set_sensitive(False)
        win = self.d.get_window()
        if win:
            win.set_cursor(Gdk.Cursor.new_from_name(Gdk.Display.get_default(), "wait"))

        def work():
            if domain and domain.is_domain(user) and user != os.environ.get("USER"):
                status, tr = domain.change_password(user, old, new)
            else:                               # one's own through PAM, which gives the new one to the keyring as well
                status, tr = run_passwd(user, old, new)
                if domain and domain.is_domain(user) and domain.sentence(tr):
                    status = "says:" + domain.sentence(tr)
            if status == "ok" and user == os.environ.get("USER"):
                network_password(user, old, new)
            if status != "ok":
                print("paneless-security: passwd:", status, " | ".join(
                    l.strip() for l in tr.splitlines() if l.strip() and "password:" not in l.lower()),
                    file=sys.stderr)
            GLib.idle_add(self.done, status)
        threading.Thread(target=work, daemon=True).start()

    def done(self, status):
        if self.d is None:
            return False
        self.d.set_sensitive(True)
        win = self.d.get_window()
        if win:
            win.set_cursor(None)
        if status == "ok":
            self.changed = True
            self.msg(MSG_CHANGED, "info", self.close)
        elif status == "badold":
            def again():
                self.e_old.set_text("")
                self.e_old.grab_focus()
            self.msg(MSG_BADOLD, "warning", again)
        elif status == "policy":
            def again():
                self.e_new.set_text("")
                self.e_conf.set_text("")
                self.e_new.grab_focus()
            self.msg(acctpolicy.refusal(), "warning", again)
        elif status == "toonew":            # younger than the policy allows, or an account that may not change it at all
            self.msg(acctpolicy.too_new() or acctpolicy.TOO_NEW, "warning")
        elif status == "denied":
            self.msg(MSG_DENIED, "error")
        elif status.startswith("says:"):    # the domain's own answer
            self.msg(status[5:], "warning")
        else:
            self.msg(MSG_FAILED, "error")
        return False


if __name__ == "__main__":
    ChangePasswordDialog(on_close=lambda c: Gtk.main_quit())
    Gtk.main()
