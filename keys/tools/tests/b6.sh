. $P/keys/tools/lib.sh
t() { # kind, seconds before y, keys
  n=$1; w=$2; shift 2; $R bg "python3 /tmp/k/letters.py $n > /tmp/t/let.$n.$w 2>/dev/null"
  for i in $(seq 60); do st | grep -q "active=\(Notepad\|Explorer\|Format\|Claude\)" && break; sleep .05; done; sleep $w; "$@"; sleep 4.4; echo "after ${w}s, $*: $(cat $T/let.$n.$w)"; }
y() { xdotool key y; }
burst() { for i in 1 2 3 4 5 6 7; do xdotool key y; sleep .25; done; }
pause() { xdotool key y; sleep .25; xdotool key y; sleep .8; xdotool key y; }
alty() { xdotool key alt+y; }
clk 640 500
for n in plain info class btnclass delete format allow polkit; do t $n 1.0 y; done
t plain 0.05 y; t plain 0.1 burst; t plain 0.12 pause; t delete 0.8 alty; t class 0.9 alty
