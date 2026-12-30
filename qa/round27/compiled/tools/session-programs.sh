N=$1; mkdir -p $HOME; cp -rT /etc/skel $HOME; cd $HOME; mkdir -p .config/$N; touch .config/$N/applied-v1
for f in /etc/X11/Xsession.d/6[1-9]*$N* /etc/X11/Xsession.d/90$N-gtk-theme; do . $f; done
xfsettingsd --no-daemon --replace >/out/xfs.log 2>&1 & sleep 1; marco >/out/marco.log 2>&1 & sleep 1.5; xsetroot -solid '#3a6ea5'
i=0; mark() { i=$((i+1)); echo r > /out/ready; while [ -e /out/ready ]; do sleep .1; done; }
maps() { for p in $(pidof $1); do echo "$1: $(grep -o "[^ ]*$N[^ ]*\.so" /proc/$p/maps | sort -u | sed 's,.*/,,' | tr '\n' ' ')"; done; }
for a in atril ristretto engrampa simple-scan transmission-gtk; do [ -x /usr/bin/$a ] || { echo "no $a"; continue; }
 /usr/local/bin/$a >/out/$a.log 2>&1 & p=$!; sleep 5; maps $a; echo "pic $((i+1)) $a"; mark; kill $p 2>/dev/null; pkill -x $a; sleep .7; done
cat > /tmp/g.py <<'P'
import gi; gi.require_version('Gtk','3.0'); from gi.repository import Gtk,GLib
w=Gtk.Window(title='Module'); w.add(Gtk.Button(label='x')); w.show_all(); GLib.timeout_add_seconds(3,Gtk.main_quit); Gtk.main(); print(open('/proc/self/maps').read().count(__import__('sys').argv[1]))
P
for m in popups/lib$N-prompt.so security/lib$N-lockcover.so officedlg/lib$N-officedlg.so; do GTK3_MODULES=$GTK3_MODULES:/usr/local/lib/$N/$m python3 /tmp/g.py ${m##*/} 2>&1 | sed "s,^,${m##*/}: ,"; done
light-locker >/out/ll.log 2>&1 & l=$!; sleep 2; maps light-locker; kill $l 2>/dev/null
if [ -x /usr/bin/soffice ]; then /usr/local/bin/libreoffice --writer --norestore >/out/lo.log 2>&1 & sleep 25; maps soffice.bin; echo "pic $((i+1)) writer"; mark; pkill soffice.bin; sleep 1; fi
$N-winkey next; echo "winkey rc $?"
wine notepad >/out/wine.log 2>&1 & sleep 90; echo "pic $((i+1)) wine notepad"; mark
wine explorer /desktop=x 2>/dev/null >/dev/null & wine winver >/dev/null 2>&1 & sleep 6; echo "pic $((i+1)) wine winver"; mark; wineserver -k; echo end
