. $P/keys/tools/lib.sh
W=2 step "Win+R" super+r; k BackSpace; xdotool type --delay 40 "winword readme.txt"; W=1 step "Shift+F10" shift+F10; shot n1; k Down; sleep .3; shot n2; k Escape; k Escape; k Escape; sleep .5
$R bg paneless-notepad; sleep 3; xdotool type --delay 40 "hello"; k shift+F10; sleep .7; shot n3; k Escape; k ctrl+z; W=1.5 step close alt+F4; W=1 step n n
$R bg paneless-notepad; sleep 3; xdotool type --delay 40 "hello"; W=1.5 step "close (save changes?)" alt+F4; W=1.5 step "n after 1.5 s" n
