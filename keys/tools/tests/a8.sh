. $P/keys/tools/lib.sh
ls_() { $R in 'cd ~/"My Documents"; for d in . Alpha Beta Gamma; do echo -n "$d: "; ls -p $d | grep -v / | tr "\n" " "; done'; echo; }
drag() { # x1 y1 x2 y2 button [mod]
  [ -n "$6" ] && xdotool keydown $6; xdotool mousemove $1 $2; sleep .15; xdotool mousedown $5; sleep .1
  for i in 1 2 3 4 5 6 7 8; do xdotool mousemove $(( $1 + ($3-$1)*i/8 )) $(( $2 + ($4-$2)*i/8 )); sleep .06; done; sleep .4; [ -n "$SH" ] && shot $SH
  xdotool mouseup $5; sleep .3; [ -n "$6" ] && xdotool keyup $6; sleep 1.2; }
$R in 'pkill -f paneless-explorer/explorer.py; cd ~/"My Documents"; rm -rf desk.txt; mkdir -p Alpha Beta Gamma/Deep/Deeper; echo 1 > one.txt; echo 2 > two.txt; echo 3 > zebra.txt'; sleep 1
$R bg 'paneless-explorer "$HOME/My Documents"'; sleep 4; say explorer; ls_
echo "== drags"; SH= drag 654 463 800 560 1 ctrl; ls_ ; SH= drag 579 463 800 560 1; ls_; echo "ctrl+shift"; SH= drag 579 463 654 387 1 "ctrl+shift"; $R in 'ls -la ~/"My Documents/Beta"'
echo "== right drag"; k Escape; SH=g5 drag 579 463 729 387 3; say rdrag; shot g6; step "m" m; sleep 1; ls_
SH= drag 879 387 800 560 3; say rdrag-same; shot g7; step esc Escape; ls_
echo "== shift drag"; SH= drag 879 387 579 387 1 shift; ls_
echo "== keys"; $R in 'cd ~/"My Documents"; echo 1 > one.txt; echo 2 > two.txt; echo 3 > zebra.txt'; sleep 1; k F5; sleep 1; k t; W=2 step "Ctrl+D" ctrl+d; step n n; k g; sleep .3; W=2 step "Delete folder" Delete; step n n
W=3 step F1 F1; step close alt+F4
echo "== slow click"; k Escape; clk 654 413; sleep .8; clk 654 413; sleep 1; shot h1; xdotool type --delay 30 "Bravo"; k Return; sleep 1; $R in 'ls ~/"My Documents"'; k ctrl+z; sleep 1; $R in 'ls ~/"My Documents"'
echo "== alt dbl"; xdotool mousemove 654 387 keydown alt click --repeat 2 --delay 90 1 keyup alt; sleep 2; say altdbl; step esc Escape
echo "== shift dbl"; xdotool mousemove 729 387 keydown shift click --repeat 2 --delay 90 1 keyup shift; sleep 3; say shiftdbl; shot h2
for i in 1 2 3 4; do W=.4 step "F6" F6; shot h3$i; done; step "Shift+Tab" shift+Tab
