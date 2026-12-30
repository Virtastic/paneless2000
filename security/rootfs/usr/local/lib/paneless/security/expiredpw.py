"""A password that must be changed before the user gets in ("User must change password at next logon", or it expired).

The logon and unlock screens (LightDMBackend in paneless-greeter.py) call ask() when PAM wants a new password after the right
old one was given, and finished() when PAM is done.  The box is the one of Windows Security > Change Password; the texts are
msgina.dll's (strings 1502, 1507, 1512, 1513, 1515, 1554, 1824).  Nothing is written down: the passwords go only to LightDM.
"""
import acctpolicy
import w2k
from changepw import MSG_CHANGED, MSG_MISMATCH, ChangePasswordDialog

EXPIRED = "Your password has expired and must be changed."
FIRST = "You are required to change your password at first logon."
BADOLD = ("The User name or old password is incorrect.  Letters in passwords must be typed using the correct case.  "
          "Make sure that Caps Lock is not accidentally on.")


class _Dialog(ChangePasswordDialog):
    def __init__(self, user, answer, cancel):
        self.answer, self.cancelled, self.first, self.retry = answer, cancel, True, None
        super().__init__(user=user)
        self.e_user.set_sensitive(False)

    def close(self, *_):                    # Cancel, Esc, the Close button
        if self.d is not None and self.d.get_sensitive():
            self.gone()
            self.cancelled()

    def gone(self):
        if self.d is not None:
            self.d.destroy()
            self.d = None

    def again(self):
        self.d.set_sensitive(True)
        self.e_new.set_text("")
        self.e_conf.set_text("")
        self.e_new.grab_focus()

    def on_ok(self):
        old, new = self.e_old.get_text(), self.e_new.get_text()
        if new != self.e_conf.get_text():
            self.msg(MSG_MISMATCH, "warning", self.again)
        elif not new:                       # an empty answer makes PAM give up
            self.msg(acctpolicy.refusal(), "warning", self.again)
        else:
            self.d.set_sensitive(False)
            if self.retry is not None:      # PAM has given up: a new logon with the same old password
                retry, self.retry = self.retry, None
                retry(old, new)
                return
            first, self.first = self.first, False
            self.answer(*((old, new, new) if first else (new, new)))


class ExpiredPassword:
    def __init__(self):
        self.box = None

    def ask(self, said, first, answer, cancel, user=""):
        """said: what PAM wrote so far.  answer(*passwords) goes on, cancel() ends the logon."""
        if not first and self.box is not None and self.box.d is not None:       # PAM did not take the new password
            self.box.answer, self.box.cancelled, self.box.first = answer, cancel, False
            self.box.msg(acctpolicy.refusal(), "warning", self.box.again)
            return
        # only a hint for the choice between two texts that are both true: another language gives the general one
        text = FIRST if any("administrator" in m.lower() for m in said) else EXPIRED

        def go(_i=None):
            self.box = _Dialog(user, answer, cancel)
        w2k.message_box(None, "Logon Message", text, icon="warning", on_done=go, winlogon=True)

    def finished(self, ok, then, said=(), retry=None):
        """said: what PAM wrote; retry(old, new) starts the logon again when only the new password was refused"""
        box = self.box
        if box is None or box.d is None:
            self.box = None
            then()
            return
        if not ok and retry and acctpolicy.why_not("\n".join(said)):
            box.retry, box.cancelled = retry, then
            box.msg(acctpolicy.refusal(), "warning", box.again)
            return
        self.box = None

        def end(_i=None):
            box.gone()
            then()
        w2k.message_box(box.d, "Change Password", MSG_CHANGED if ok else BADOLD, icon="info" if ok else "warning", on_done=end)
