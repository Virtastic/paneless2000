#!/usr/bin/python3
"""At the logon, before the desktop: "Your password will expire in %d days.  Do you want to change it now?" (msgina.dll 1503, 1504), from the
day on that Local Security Policy > "Prompt user to change password before expiration" names.  Yes opens Change Password, No or 60
seconds without an answer go on, as in Winlogon.  Run by /etc/X11/Xsession.d/20paneless-password-expiry; without a policy for the age of
passwords it ends at once, before it loads a toolkit."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import acctpolicy  # noqa: E402

WAIT = 60


def look(Gdk, Gtk):
    """Size, letters and buttons of the logon screen: no settings program of the desktop runs yet"""
    import importlib.util
    spec = importlib.util.spec_from_file_location('paneless_greeter', '/usr/share/paneless-greeter/paneless-greeter.py')
    greeter = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(greeter)
    conf = greeter.load_conf(greeter.CONFIG)
    greeter.apply_settings(conf, greeter.choose_scale(conf))
    css = Gtk.CssProvider()
    css.load_from_path('/usr/share/themes/PANELESS/gtk-3.0/paneless-combos.css')
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)


def main():
    if not os.environ.get('DISPLAY'):
        return
    policy = acctpolicy.read()
    if not policy['max_age']:
        return
    _age, least, left = acctpolicy.ages()
    if left is None or least >= acctpolicy.FOREVER or not 0 <= left <= policy['warn'] or acctpolicy.too_new():
        return
    import changepw
    import w2k
    from w2k import Gdk, GLib, Gtk
    look(Gdk, Gtk)
    text = 'Your password expires today.  Do you want to change it now?' if left == 0 else \
        'Your password will expire in %d days.  Do you want to change it now?' % left
    d = None

    def answer(i):
        GLib.source_remove(clock)
        if i == 0:
            changepw.ChangePasswordDialog(on_close=lambda _c: Gtk.main_quit())
        else:
            Gtk.main_quit()

    def late():
        d.buttons[1].clicked()
        return True
    clock = GLib.timeout_add_seconds(WAIT, late)
    root = Gdk.Screen.get_default().get_root_window()
    root.set_background_rgba(Gdk.RGBA(*w2k.DESKTOP, 1))
    d = w2k.message_box(None, 'Logon Message', text, icon='warning', buttons=('_Yes', '_No'), on_done=answer, winlogon=True)
    Gtk.main()


if __name__ == '__main__':
    main()
