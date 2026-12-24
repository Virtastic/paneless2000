. $P/keys/tools/lib.sh
l() { $R in 'ls ~/Desktop | grep -v "\.desktop$" | tr "\n" " "'; echo; }
$R in 'echo x > ~/Desktop/note.txt; echo y > ~/Desktop/zeta.txt'; sleep 2
clk 640 500; k z; sleep .8; clk 51 504; sleep 1; shot t5; xdotool type --delay 40 "yoyo"; k Return; sleep 1.5; l
W=1.5 step Ctrl+D ctrl+d; W=1.5 step y y; l; k ctrl+z; sleep 1.5; l
clk 640 500; k n; sleep .3; clk 51 434; sleep .1; clk 51 434; sleep 2; say "double click opens"; k alt+F4; sleep .5
k ctrl+a; W=1 step "F2 with all selected" F2
clk 640 500; sleep .3; clk 51 434; sleep .8; xdotool mousemove 51 420 mousedown 1; for i in 1 2 3 4 5 6; do xdotool mousemove $((51+i*40)) $((420+i*20)); sleep .06; done; xdotool mouseup 1; sleep 1.2; say "drag icon"; shot t6
