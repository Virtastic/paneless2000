. $P/keys/tools/lib.sh
echo "== radio"; $R bg 'paneless-explorer "$HOME/My Documents"'; sleep 4; W=3 step "Folder Options" alt+t o; k Tab; sleep .5; k Down; sleep .8; shot x1; k Down; sleep .8; shot x2; k Up; sleep .8; shot x3; k Tab; k Right; sleep .8; shot x4; step esc Escape
echo "== edit menus"; W=2 step "Win+R" super+r; k BackSpace; sleep .3; xdotool type --delay 40 "winword readme.txt"; sleep .3; eval $(xdotool getactivewindow getwindowgeometry --shell); W=1 clk $((X+110)) $((Y+72)) 3; shot x5; k Escape; k Escape; k Escape; sleep .5
$R bg paneless-notepad; sleep 3; xdotool type --delay 40 "hello world"; sleep .5; clk 500 330 1 2; W=1 clk 500 330 3; shot x6; k Escape; k ctrl+a; sleep .3; k ctrl+x; sleep .4; k ctrl+v; k ctrl+v; sleep .5; shot x7; k ctrl+z; sleep .5; shot x8
echo "== wordpad"; $R bg 'command -v paneless-wordpad && paneless-wordpad'; sleep 3; say wp
