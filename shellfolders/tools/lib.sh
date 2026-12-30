# sourced by the tests: k = send keys (XTEST), st = window state line, step "label" keys... = keys, wait $W, state
KD=/tmp/paneless-scratch/sf; NAME=${NAME:-sf}; T=$KD/run-$NAME
HERE="$(dirname "${BASH_SOURCE[0]}")"; R=$HERE/run.sh
export DISPLAY=$(cat $T/display)
k() { xdotool key --clearmodifiers --delay 40 "$@"; }
st() { python3 -I $HERE/xstate.py; }
step() { local d=$1; shift; k "$@"; sleep ${W:-1}; echo "$d [$*]: $(st)"; }
say() { echo "$1: $(st)"; }
clk() { xdotool mousemove $1 $2; sleep 0.1; xdotool click ${4:+--repeat $4 --delay 90} ${3:-1}; sleep ${W:-0.6}; }
shot() { import -window root $KD/$1.png; }
# w NAME = shot of the active window with its frame; app 'command' = start with the fake tools in the PATH
w() { local i x y W H l r t b; i=$(xdotool getactivewindow); xprop -id $i WM_CLASS | grep -q xfdesktop && { echo "$1: NO WINDOW"; magick -size 90x20 xc:red $KD/$1.png; return; }; eval "$(xdotool getwindowgeometry --shell $i | sed 's/^WIDTH=/W=/; s/^HEIGHT=/H=/; s/^X=/x=/; s/^Y=/y=/' | grep '^[xyWH]=')"
  IFS=', ' read -r l r t b <<< "$(xprop -id $i _NET_FRAME_EXTENTS | grep -o '[0-9].*' || echo 0,0,0,0)"
  import -window root -crop $((W+l+r))x$((H+t+b))+$((x-l))+$((y-t)) +repage $KD/$1.png; }
app() { "$R" bg "export PANELESS_NET_MOCK=1 DBUS_SYSTEM_BUS_ADDRESS=unix:path=/tmp/rt/sysbus PATH=/tmp/k/fakecups:\$PATH; $* > /tmp/t/app.log 2>&1" < /dev/null; sleep ${A:-3}; }
errs() { grep -v 'Theme parsing\|Locale not\|Using the fallback\|^$' $T/app.log; }
closeall() { local w; for w in $(xprop -root _NET_CLIENT_LIST | sed 's/.*# //; s/,//g'); do xprop -id $w WM_CLASS | grep -q "xfdesktop\|[Pp]anel" || xdotool windowclose $w; done; sleep 0.7; }
