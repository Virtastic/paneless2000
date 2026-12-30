# inside: starts a session of ours in Xvfb, takes pictures
export HOME=/home/User USER=User; mkdir -p $HOME $XDG_RUNTIME_DIR; chmod 700 $XDG_RUNTIME_DIR; cp -rT /etc/skel $HOME; cd $HOME; N=$1
export XDG_CONFIG_DIRS=/etc/xdg/xdg-xubuntu:/etc/xdg XDG_DATA_DIRS=/usr/share/xfce4:/usr/local/share:/usr/share XDG_CURRENT_DESKTOP=XFCE XDG_SESSION_DESKTOP=xubuntu DESKTOP_SESSION=xubuntu XDG_SESSION_TYPE=x11 XDG_MENU_PREFIX=xfce-
for f in /etc/X11/Xsession.d/6[1-9]*$N*; do . $f; done; [ -r /etc/X11/Xsession.d/90$N-gtk-theme ] && . /etc/X11/Xsession.d/90$N-gtk-theme
echo "GTK3_MODULES=$GTK3_MODULES GTK_THEME=$GTK_THEME"
mkdir -p $HOME/.config/$N; touch $HOME/.config/$N/applied-v1
xsettingsd=; xfconfd() { :; }
xfsettingsd --no-daemon --replace >/out/xfsettingsd.log 2>&1 & sleep 1
xrandr --output screen --primary >/out/xrandr.log 2>&1; xrandr >>/out/xrandr.log
marco >/out/marco.log 2>&1 & sleep 1.5
/usr/bin/xfce4-panel >/out/panel.log 2>&1 & sleep 3
/usr/bin/xfdesktop >/out/xfdesktop.log 2>&1 & sleep 4
xsetroot -cursor_name left_ptr
mark() { echo ready$1 > /out/ready; while [ -e /out/ready ]; do sleep .1; done; }
mark 1
python3 /usr/local/bin/$N-notepad >/out/np.log 2>&1 & 
( command -v mousepad >/dev/null && mousepad ) >/out/mousepad.log 2>&1 &
sleep 4; mark 2
python3 -I - <<'P' >/out/gtk.log 2>&1 &
import gi; gi.require_version('Gtk','3.0'); from gi.repository import Gtk,GLib
w=Gtk.Window(title='Test window'); b=Gtk.Box(orientation=1,spacing=6,border_width=10); w.add(b)
c=Gtk.ComboBoxText(); [c.append_text(x) for x in ('One','Two','Three')]; c.set_active(0); b.add(c)
e=Gtk.Entry(text='Text'); b.add(e); b.add(Gtk.CheckButton.new_with_mnemonic('_Check')); b.add(Gtk.Button.new_with_mnemonic('_Button')); w.move(60,60); w.show_all()
m=Gtk.MessageDialog(transient_for=w,message_type=Gtk.MessageType.WARNING,buttons=Gtk.ButtonsType.YES_NO,text='The file has changed.\n\nDo you want to save the changes?'); m.show_all(); m.move(300,200)
a=Gtk.AboutDialog(program_name='X'); 
f=Gtk.FileChooserDialog(title='Open',action=Gtk.FileChooserAction.OPEN); f.add_buttons('Cancel',0,'Open',1); f.show_all(); f.move(420,300)
GLib.timeout_add_seconds(40,Gtk.main_quit); Gtk.main()
P
sleep 5; mark 3
for p in marco xfce4-panel xfdesktop python3; do for i in $(pidof $p); do echo "$p $i: $(grep -o "[^ ]*$N[^ ]*\.so" /proc/$i/maps | sort -u | sed 's,.*/,,' | tr '\n' ' ')"; done; done
xprop -root | grep -i "$N"; for w in $(xprop -root _NET_CLIENT_LIST | sed 's/.*# //;s/,//g'); do xprop -id $w | grep -iE "$N|^WM_CLASS|WM_PROTOCOLS" | tr '\n' ';'; echo; done
mark 4
G4=$(ls /etc/X11/Xsession.d /etc/profile.d | grep -i gtk4); python3 -I - <<'P' >/out/gtk4.log 2>&1 &
import gi; gi.require_version('Gtk','4.0'); from gi.repository import Gtk,GLib
l=GLib.MainLoop(); w=Gtk.Window(title='GTK4 window',default_width=300,default_height=200); b=Gtk.Box(orientation=1,spacing=6)
for x in (Gtk.Entry(text='Text'),Gtk.CheckButton(label='Check'),Gtk.Button(label='Button'),Gtk.DropDown.new_from_strings(['One','Two'])): b.append(x)
w.set_child(b); w.present(); GLib.timeout_add_seconds(20,l.quit); l.run()
P
sleep 4; mark 5
for i in $(pidof python3); do echo "python3 $i: $(grep -o "[^ ]*$N[^ ]*\.so" /proc/$i/maps | sort -u | sed 's,.*/,,' | tr '\n' ' ')"; done | grep -i gtk4
xdotool version 2>/dev/null; /usr/local/bin/$N-winkey --help >/out/winkey.log 2>&1 & sleep 1
