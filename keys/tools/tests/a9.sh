. $P/keys/tools/lib.sh
drag() { [ -n "$6" ] && xdotool keydown $6; xdotool mousemove $1 $2; sleep .15; xdotool mousedown $5; sleep .1
  for i in 1 2 3 4 5 6 7 8; do xdotool mousemove $(( $1 + ($3-$1)*i/8 )) $(( $2 + ($4-$2)*i/8 )); sleep .06; done; sleep .4
  xdotool mouseup $5; sleep .3; [ -n "$6" ] && xdotool keyup $6; sleep 1.2; }
ls_() { $R in 'cd ~/"My Documents"; for d in . Alpha Beta Gamma; do echo -n "$d: "; ls -p $d | grep -v / | tr "\n" " "; done'; echo; }
$R in 'cd ~/"My Documents"; mkdir -p Alpha/A1/A2 Beta Gamma/Deep/Deeper; echo 1 > one.txt; echo 2 > two.txt; echo 3 > zebra.txt'
W=3 step "Win+R" super+r; W=1 step "F1 in Run" F1; shot q1; k Escape; k Escape
echo "== PrtSc"; W=2 step "PrtSc" Print; clip; W=2 step "Alt+PrtSc(desktop)" alt+Print; clip
$R bg 'paneless-explorer "$HOME/My Documents"'; sleep 4; W=2 step "Alt+PrtSc" alt+Print; clip
echo "== right drag menu"; drag 579 463 729 387 3; say rdrag; step "m" m; sleep 1; ls_; drag 879 387 800 560 3; say same; step c c; sleep 1; ls_
echo "== tree"; $R bg 'paneless-explorer /e, "$HOME/My Documents"'; sleep 4; say tree; k F6; k F6; sleep .3; shot r1; k KP_Subtract; sleep .4; shot r2; k KP_Add; sleep .4; k KP_Multiply; sleep 1; shot r3; k b; sleep .8; shot r4; k Home; sleep .5; shot r5; k alt+F4; sleep .5
echo "== title bar"; eval $(xdotool getactivewindow getwindowgeometry --shell); say w; W=1 clk $((X+200)) $((Y-10)) 1 2; say "dbl title"; W=1 clk 400 10 1 2; say "dbl title again"; W=1 clk $((X+200)) $((Y-10)) 3; say "right title"; k Escape; W=.8 clk $((X+6)) $((Y-10)); say "sysmenu click"; k Escape; sleep .6
xdotool mousemove 200 1010; W=1 clk 200 1010 3; say "taskbar button right"; shot r6; k Escape; W=1 clk $((X+6)) $((Y-10)) 1 2; say "dbl sysmenu icon"
