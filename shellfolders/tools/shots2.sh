# every window of the second round, at the scale the harness runs with (Z=1 or 2). usage: Z=2 t.sh ". $PWD/shots2.sh"; pictures in $KD/s$Z-NAME.png
Z=${Z:-1}; O=s$Z; m() { clk $(($1*Z)) $(($2*Z)) ${3:-1}; }
waitw() { local i; for i in $(seq 60); do case "$(xdotool getactivewindow getwindowname 2>/dev/null)" in $1) sleep 0.8; return 0;; esac; sleep 0.25; done; echo "no window $1"; }
s() { w $O-$1; }
cp "$HERE/../../fonts/rootfs/usr/local/lib/paneless/gtk-theme-add-2x.py" $T/add2x.py; "$R" in 'python3 /tmp/t/add2x.py /usr/share/themes/PANELESS > /dev/null 2>&1'     # the build does this too: doubled theme pictures
closeall; rm -f $T/cups.auth $T/cups.newusb $T/nm.deny; : > $T/cups.log; : > $T/nm.log
app paneless-cpl2 addprinter; waitw 'Add Printer*'; s ap-welcome; k alt+n; sleep 0.8; k alt+a; sleep 0.3; s ap-where; k alt+n; sleep 2; s ap-port; k alt+n; sleep 2.5; k h; sleep 0.4; s ap-driver; k alt+n; sleep 0.8; s ap-name; k alt+n; sleep 0.8; s ap-sharing; k alt+n; sleep 0.8; s ap-test; k alt+n; sleep 0.8; s ap-finish; k Escape; sleep 0.5
app paneless-cpl2 addprinter; waitw 'Add Printer*'; k alt+n; sleep 0.8; k alt+e; k alt+n; sleep 0.8; s ap-locate; k alt+n; sleep 3; s ap-browse; k Escape; sleep 0.5
app paneless-cpl2 addprinter; waitw 'Add Printer*'; k alt+n; sleep 0.8; k alt+a; k alt+n; sleep 2; k alt+c; k alt+n; waitw 'Add Standard*'; s tcp-welcome; k alt+n; sleep 0.7; xdotool type 10.1.2.50; s tcp-add; k Escape; sleep 0.5; k Escape; sleep 0.5
for t in General Sharing Ports Advanced 'Device Settings'; do app "paneless-cpl2 printerprops HP_LaserJet_4000 '$t'"; waitw '*Properties'; s pp-${t%% *}; k Escape; sleep 0.4; done
app paneless-cpl2 printerprefs HP_LaserJet_4000; waitw '*Preferences'; s pf-layout; k alt+v; sleep 1.5; s pf-advanced; closeall
app paneless-cpl2 printerprefs Canon_BJC-4400; waitw '*Preferences'; s pf-noduplex; closeall
app paneless-cpl2 netwizard; waitw 'Network Conn*'; s nc-welcome; k alt+n; sleep 0.8; s nc-type; k Down; k alt+n; sleep 0.8; xdotool type vpn.example.com; s nc-dest; k alt+n; sleep 0.8; s nc-avail; k alt+n; sleep 0.8; s nc-finish; k alt+n; k Return; waitw 'Connect *'; xdotool type carol; k Tab; xdotool type Wrong-Pw-9; s nc-connect; k Return; waitw 'Error*'; s nc-error; k Return; sleep 0.5; k ctrl+a; xdotool type Right-Pw-1; k Return; waitw 'Connection Comp*'; s nc-done; k Return; sleep 0.5
app paneless-cpl2 netwizard; waitw 'Network Conn*'; k alt+n; sleep 0.8; k Up; k alt+n; sleep 0.8; s nc-isp; k Escape; sleep 0.5
app paneless-explorer shell:ncpa; waitw 'Network and*'; sleep 1; s nc-folder; closeall
app paneless-explorer /usr/share; waitw share; sleep 1; i=$(xdotool getactivewindow); eval "$(xdotool getwindowgeometry --shell $i)"; IFS=', ' read -r l r t b <<< "$(xprop -id $i _NET_FRAME_EXTENTS | grep -o '[0-9].*')"
clk $((X+540*Z)) $((Y-t+84*Z)); sleep 0.8; shot $O-ad-full; magick $KD/$O-ad-full.png -crop $((608*Z))x$((300*Z))+$((X-l))+$((Y-t)) +repage $KD/$O-ad-list.png; k Escape; closeall
app paneless-explorer shell:printers; sleep 1; s pr-folder; closeall
errs; grep INVALID $T/nm.log
