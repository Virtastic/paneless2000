#!/bin/bash
# failure matrix; NAME must be a running harness. usage: tests.sh [case...]
cd "$(dirname "${BASH_SOURCE[0]}")/.."; T=/tmp/paneless-scratch/i3/h-$NAME; O=${OUT:-screenshots/tests}; mkdir -p $O
in_() { tools/run.sh cmd "$1"; }
state() { in_ 'bash /tmp/fd/tools/state.sh'; sleep 1; printf '   %-34s %s\n' "$1" "$(grep RESULT $T/cmd.log | tail -1 | cut -c8-)"; }
key() { tools/run.sh x xdotool key "$@"; }
shot() { tools/run.sh shot $O/$1.png; }
clean() { in_ 'pkill -KILL -f "[s]tandin.py"; pkill -f "[u]buntu-desktop-bootstrap"; pkill -KILL -f "[s]etup-welcome.py"'; sleep 4; rm -f $T/standin.log; }
start() { rm -f $T/standin.log; in_ "$1 paneless-setup"; sleep 4; key Return; sleep ${2:-5.5}; }
kill_() { in_ "pkill -$1 -f '$2'"; }
c_dialog() { start; state "installer up"; key a; kill_ USR2 "[s]tandin.py"; sleep 1.5; key s e c; sleep .5; state "password dialog open"; shot dialog; echo "   keys: $(grep key $T/standin.log | cut -d' ' -f2- | tr '\n' ';')"; clean; state "after"; }
c_crash() { start; kill_ KILL "[s]tandin.py"; sleep 1.5; state "installer SIGKILLed, 1.5 s later"; shot crash; }
c_launcherkill() { start; kill_ KILL "[u]buntu-desktop-bootstrap"; sleep 5; state "launcher killed, window still there"; clean; state "then the window too"; }
c_exit() { start; kill_ TERM "[s]tandin.py"; sleep 1.5; state "installer quits normally"; }
c_cancel() { rm -f $T/standin.log; in_ paneless-setup; sleep 4; state "welcome page"; key Escape; sleep 1.5; state "cancelled (Esc)"; }
c_bgkill() { start; kill_ KILL "[s]etup-backdrop.py --watch"; sleep 2; state "background SIGKILLed"; key b; sleep .3; echo "   keys: $(grep key $T/standin.log | cut -d' ' -f2- | tr '\n' ';')"; shot bgkill; clean; state "after"; }
c_bgstop() { start; kill_ STOP "[s]etup-backdrop.py --watch"; sleep 1.5; key c; kill_ USR2 "[s]tandin.py"; sleep 1.5; key d; sleep .3; state "background frozen, dialog opened"; echo "   keys: $(grep key $T/standin.log | cut -d' ' -f2- | tr '\n' ';')"; clean; state "installer gone"; }
c_supkill() { start; kill_ KILL "[s]etup-backdrop-run"; sleep 1; state "supervisor SIGKILLed"; clean; state "installer gone"; }
c_bothkill() { start; in_ 'pkill -KILL -f "[s]etup-backdrop"'; sleep 2; state "both SIGKILLed"; shot bothkill; clean; state "after"; }
c_minimise() { start; in_ 'xdotool x 2>/dev/null; wmctrl -k on'; sleep 1.5; state "show desktop on"; shot showdesktop; in_ 'wmctrl -k off'; sleep 1.5; state "show desktop off"; clean; }
c_panel() { start; in_ 'pkill -KILL -x xfce4-panel; sleep 1; pgrep -x xfce4-panel || setsid xfce4-panel >/dev/null 2>&1 &'; sleep 6; state "panel restarted"; shot panelrestart; clean; state "after"; }
c_wm() { start; in_ 'setsid marco --replace >/dev/null 2>&1 &'; sleep 4; state "marco replaced"; shot wmrestart; key e; sleep .3; echo "   keys: $(grep key $T/standin.log | cut -d' ' -f2- | tr '\n' ';')"; clean; state "after"; }
c_nowm() { start; in_ 'pkill -KILL -x marco'; sleep 2; state "no window manager"; shot nowm; clean; in_ 'setsid marco --replace >/dev/null 2>&1 &'; sleep 3; state "after"; }
c_second() { start; in_ 'PANELESS_SETUP_NO_WELCOME=1 paneless-setup'; sleep 6; state "started twice"; echo "   backgrounds: $(tools/run.sh x xdotool search --class Paneless-setup-backdrop | wc -l)"; clean; state "after"; }
c_nocaption() { start "PANELESS_SETUP_NO_CAPTION=1"; state "no caption"; shot nocaption; clean; }
c_nobackdrop() { start "PANELESS_SETUP_NO_BACKDROP=1"; state "no backdrop"; shot nobackdrop; clean; }
c_broken() { for b in 'exit 1' 'import nosuchmodule' 'syntax error ('; do in_ "mount | grep -q x; cp /usr/local/lib/paneless/installer/setup-backdrop.py /tmp/bd.bak; echo '$b' > /usr/local/lib/paneless/installer/setup-backdrop.py"; sleep .5; start; state "backdrop is '$b'"; in_ 'cat /tmp/bd.bak > /usr/local/lib/paneless/installer/setup-backdrop.py'; clean; done; shot broken; }
c_nowindow() { rm -f $T/standin.log; in_ "STANDIN_DELAY=8 paneless-setup"; sleep 4; key Return; sleep 4; state "installer slow to show (8 s)"; shot slowstart; sleep 7; state "then shown"; clean; state "after"; }
c_fullscreen() { start "STANDIN_FULLSCREEN=1"; state "fullscreen installer"; shot fullscreen; clean; }
for c in "${@:-dialog}"; do echo "== $c"; c_$c; done
