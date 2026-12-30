. $P/keys/tools/lib.sh
$R in 'cd ~/"My Documents"; mkdir -p Alpha/A1 Beta Gamma; echo 1 > one.txt'
echo "== alt+down combo, tree arrows, menu key, shift+close"
W=3 step "Shut Down" super; k u; sleep 3; step "Alt+Down" alt+Down; k Escape; sleep .4; say afteresc; k Escape; sleep .5
$R bg 'paneless-explorer /e, "$HOME/My Documents"'; sleep 4; k F6; k F6; sleep .3; k Down; sleep .5; k Right; sleep .6; shot s1; k Left; sleep .5; k Left; sleep .5; shot s2
W=1 step "Menu key" Menu; k Escape; W=1 step "Shift+F10" shift+F10; k Escape; k Escape
xdotool search --name "My Documents" >/dev/null; k F6; k o; sleep .5; W=1 step "Menu key on file" Menu; k Escape; W=1.5 step "Shift+Delete" shift+Delete; step Esc Escape
k ctrl+a; sleep .4; shot s3
echo "== shift+drag / alt menu mode"; k alt; sleep .5; shot s4; k Down; sleep .5; shot s5; k Escape; k Escape
eval $(xdotool getactivewindow getwindowgeometry --shell); echo "$X $Y $WIDTH"; xdotool keydown shift; clk $((X+WIDTH-12)) $((Y-10)); xdotool keyup shift; sleep .6; say "Shift+click Close"
echo "== 5x shift"; for i in 1 2 3 4 5; do xdotool key Shift_L; sleep .1; done; sleep 1; say sticky
