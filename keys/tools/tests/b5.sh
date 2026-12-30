. $P/keys/tools/lib.sh
$R in 'cd ~/"My Documents"; mkdir -p Alpha Beta; echo 1 > one.txt; echo 2 > two.txt'
W=2 step "Win+R" super+r; k BackSpace; xdotool type --delay 40 "winword readme.txt"; W=1 step "Shift+F10 in Run" shift+F10; shot u3; k Escape; W=1 step F1 F1; shot u4; k Escape; k Escape; sleep .5; k Escape
$R bg 'paneless-explorer "$HOME/My Documents"'; sleep 5; say expl
xdotool mousemove 1070 580 mousedown 3; for i in 1 2 3 4 5 6 7 8; do xdotool mousemove $((1070+i*18)) $((580+i*2)); sleep .06; done; sleep .4; xdotool mouseup 3; sleep 1; say "right drag"; shot u8; k Escape; k Escape
clk 1070 640; sleep 1.2; clk 1070 640; sleep 1.2; shot u9; k Escape
