# sourced by the tests: k = send keys (XTEST), st = window state line, step "label" keys... = keys, wait $W, state
KD=/tmp/paneless-scratch/keys-t; NAME=${NAME:-keys}; T=$KD/run-$NAME
HERE="$(dirname "${BASH_SOURCE[0]}")"; R=$HERE/run.sh
export DISPLAY=$(cat $T/display)
k() { xdotool key --clearmodifiers --delay 40 "$@"; }
clip() { $R in "python3 /tmp/k/clip.py 2>/dev/null"; }
st() { python3 -I $HERE/xstate.py; }
step() { local d=$1; shift; k "$@"; sleep ${W:-1}; echo "$d [$*]: $(st)"; }
say() { echo "$1: $(st)"; }
clk() { xdotool mousemove $1 $2; sleep 0.1; xdotool click ${4:+--repeat $4 --delay 90} ${3:-1}; sleep ${W:-0.6}; }
shot() { import -window root $KD/$1.png; }
