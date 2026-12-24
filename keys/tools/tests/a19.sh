. $P/keys/tools/lib.sh
$R in 'echo x > ~/Desktop/note.txt; echo y > ~/Desktop/zeta.txt'; sleep 2
clk 640 500; k n; sleep .8; xdotool mousemove 51 434 click --repeat 2 --delay 150 1; sleep 3; say "double click on selected label"; k alt+F4; sleep 1
clk 640 500; sleep .3; xdotool mousemove 51 434 click --repeat 2 --delay 150 1; sleep 3; say "double click unselected"; k alt+F4; sleep 1
xdotool mousemove 51 405 click --repeat 2 --delay 150 1; sleep 3; say "double click selected icon"; k alt+F4; sleep 1
clk 640 500; sleep .3; clk 51 434; sleep .8; xdotool mousemove 51 434 mousedown 1; sleep .1; for i in 1 2 3 4 5 6; do xdotool mousemove $((51+i*40)) $((434+i*20)); sleep .06; done; xdotool mouseup 1; sleep 1.2; say "drag by the label"; shot t6
