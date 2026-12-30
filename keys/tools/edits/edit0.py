import sys
b=sys.argv[1]+'/'
def sub(f,pairs):
    s=open(b+f).read()
    for o,n in pairs:
        assert s.count(o)==1,(f,o[:70],s.count(o)); s=s.replace(o,n)
    open(b+f,'w').write(s)
sub('rootfs/usr/local/bin/paneless-session-setup',[
 ('ks "<Super>l"               paneless-lock\n',''),
 ('touch "$MARK"\n','# --- Windows 2000 keyboard shortcuts, mouse and key-repeat timing (keys/), after everything that binds keys ---\n[ -x /usr/local/lib/paneless/keys/keys-setup ] && /usr/local/lib/paneless/keys/keys-setup\n\ntouch "$MARK"\n')])
sub('everyday/rootfs/usr/local/bin/paneless-everyday-setup',[
 ('ks "<Super>m"  "wmctrl -k on"                  # Minimize all windows\n',''),
 ("(Search+Shift+Back on eve: F1 is keyd's)","(Search+Alt+Back on eve)"),
 ("# Show Desktop (Win+D) is marco's own toggle\ngsettings set org.mate.Marco.global-keybindings show-desktop '<Mod4>d' 2>/dev/null || true\n",
  "# Win+D/M/Tab/Break/U: keys/ (marco never sees Super chords while the Super key opens the Start menu)\n")])
sub('startmenu/rootfs/usr/local/bin/paneless-startmenu',[
 ('        self.menu.connect("deactivate", self._on_deactivate)\n','        self.menu.connect("deactivate", self._on_deactivate)\n        self.menu.connect("hide", self._on_deactivate)     # popdown() (Win / Ctrl+Esc again) emits no deactivate\n'),
 ('"utilman": (["xfce4-accessibility-settings.desktop"], None)','"utilman": (["paneless-utilman.desktop", "xfce4-accessibility-settings.desktop"], None)')])
sub('helpbtn/rootfs/usr/lib/python3/dist-packages/paneless_helpbtn.py',[
('''            GLib.idle_add(lambda: (wt.start(), False)[1])
            return True
        return False
    win.connect("key-press-event", on_key)
''','''            GLib.idle_add(lambda: (wt.start(), False)[1])
            return True
        if ev.keyval == Gdk.KEY_F1 and not ev.state & Gtk.accelerator_get_default_mod_mask() and not wt.active:
            wt.help_focus()              # Win2K: F1 explains the control that has the focus
            return True
        return False
    win.connect("key-press-event", on_key)
'''),
('''    def show_popup(self, text, rx, ry):
''','''    def help_focus(self):
        """F1: the What's This? text of the focused control, under that control."""
        target = self.win.get_focus() or self.win
        text = _help_for(target)
        if paneless_whatsthis and text is paneless_whatsthis.NO_HELP:
            return
        a = target.get_allocation()
        r = target.translate_coordinates(self.win, a.width // 2, a.height)
        o = self.win.get_window().get_origin()
        x, y = r if r else (a.width // 2, a.height)
        self.show_popup(text or NO_TOPIC, o[-2] + x, o[-1] + y)

    def show_popup(self, text, rx, ry):
''')])
sub('pixelbook/rootfs/usr/share/pixelbook-kit/paneless/keyd-eve.conf',[
('''[control+alt]
# Ctrl+Alt+Backspace''','''[meta+alt]
# Windows shortcuts whose second key this keyboard lacks, or [meta] turns into a plain F-key. Alt, not Shift, because
# Search+Shift+Back must stay Shift+F1 (What's This?) and Windows 2000 uses neither Alt+F1 nor Alt+F7.
# Search+Alt+Back = Win+F1 (Windows Help), Search+Alt+Play/Pause = Win+Break (System Properties)
f1 = M-f1
f7 = M-pause

[control+alt]
# Ctrl+Alt+Brightness down = Alt+Print Screen (copies the active window; Ctrl+Brightness down copies the screen)
f5 = A-print
# Ctrl+Alt+Backspace''')])
