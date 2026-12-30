. $P/keys/tools/lib.sh
l() { $R in 'ls ~/Desktop | grep -v "\.desktop$" | tr "\n" " "'; echo; }
$R in 'echo x > ~/Desktop/note.txt; cd ~/"My Documents"; mkdir -p Alpha Beta; echo 1 > one.txt; echo 2 > two.txt'; sleep 2
W=2 step "PrtSc" Print; clip
clk 1300 1100; k n; sleep .3; k F2; sleep .7; shot u1; xdotool type --delay 40 memo; k Return; sleep 1.5; l; shot u2; k ctrl+z; sleep 1.5; l
sleep 1; W=3 step "Win+R" super+r; k BackSpace; xdotool type --delay 40 "winword readme.txt"; sleep .3; eval $(xdotool getactivewindow getwindowgeometry --shell); echo "run $X $Y $WIDTH $HEIGHT"; W=1 clk $((X+240)) $((Y+145)) 3; say editmenu; shot u3; k Escape; W=1 step F1 F1; shot u4; k Escape; k Escape; sleep .5
$R bg 'paneless-explorer "$HOME/My Documents"'; sleep 5; k alt; sleep .5; shot u5; k Escape
eval $(xdotool getactivewindow getwindowgeometry --shell); echo "expl $X $Y $WIDTH $HEIGHT"
W=1 clk $((X+400)) $((Y-20)) 1 2; say "dbl title"; W=1 clk 800 20 1 2; say again; W=1 clk $((X+12)) $((Y-20)); say "sysmenu click"; k Escape; sleep .8; W=1 clk $((X+12)) $((Y-20)) 1 2; say "dbl sysmenu icon"
W=1 step "Win+D" super+d; W=3 step "Win+U" super+u; shot u6; step esc Escape; W=3 step "Alt+F4 desktop" alt+F4; k Escape
