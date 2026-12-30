. $P/keys/tools/lib.sh
echo "== keys that must do nothing"; clk 640 500
for x in super+l super+t super+w super+p super+b super+s super+x alt+F1 alt+F2 alt+F3 shift+Print ctrl+alt+t ctrl+alt+f ctrl+alt+l ctrl+alt+Escape alt+F9 alt+F10 alt+F5 alt+F7 alt+F8 ctrl+alt+Right ctrl+alt+Up ctrl+alt+Tab alt+super+s; do k $x; sleep .5; r=$(st); [ "$r" = "active=Desktop | windows=none" ] && echo "ok nothing: $x" || { echo "SOMETHING: $x $r"; k Escape; sleep .5; }; done; clk 700 520; say "desktop alive"
echo "== window switching"; $R bg 'paneless-explorer "$HOME/My Documents"'; sleep 3; $R bg paneless-notepad; sleep 2; $R bg paneless-calc; sleep 2; say three
step "Alt+Tab" alt+Tab; step "Alt+Shift+Tab" alt+shift+Tab; step "Alt+Esc" alt+Escape; step "Alt+Esc" alt+Escape; step "Alt+Shift+Esc" alt+shift+Escape; step "Alt+F6" alt+F6
step "Alt+Space" alt+space; step "n" n; step "alt+tab back" alt+Tab; k alt+space; sleep .5; step x x; k alt+space; sleep .5; step r r; k alt+space; sleep .5; step c c
W=2 step "Ctrl+Shift+Esc" ctrl+shift+Escape; step close alt+F4; W=3 step "Ctrl+Alt+Del" ctrl+alt+Delete; step Esc Escape
echo "== alt+drag must not move"; eval $(xdotool getactivewindow getwindowgeometry --shell); a="$X,$Y"; xdotool keydown alt mousemove $((X+300)) $((Y+300)) mousedown 1 mousemove $((X+360)) $((Y+340)) mousemove $((X+380)) $((Y+350)) mouseup 1 keyup alt; sleep .5; eval $(xdotool getactivewindow getwindowgeometry --shell); echo "alt+drag: $a -> $X,$Y"
echo "== dialogs"; for w in "Notepad" "Calculator"; do xdotool search --name "$w" windowactivate 2>/dev/null; done; sleep .5; $R bg 'paneless-cpl keyboard'; sleep 4; say cpl; shot v0; k ctrl+Tab; sleep .5; shot v1; k ctrl+shift+Tab; sleep .5; k Tab; sleep .3; shot v2; k Escape; sleep 1; say esc
$R bg 'paneless-explorer "$HOME/My Documents"'; sleep 3; W=3 step "Folder Options" alt+t o; k Tab; sleep .3; shot v3; k Down; sleep .3; shot v4; k Up; k Tab; k Tab; k Tab; k Tab; sleep .3; shot v5; k space; sleep .5; shot v6; k alt+e; sleep .3; shot v7; step "Enter=OK" Return
echo "== combo F4"; W=3 step "Shut Down" super; k u; sleep 3; say sd; k F4; sleep .6; say F4; shot v8; k Down; k Return; sleep .4; shot v9; step esc Escape
