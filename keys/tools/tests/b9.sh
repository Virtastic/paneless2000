. $P/keys/tools/lib.sh
$R in 'echo x > ~/Desktop/note.txt'; sleep 2
clk 640 960; k n; W=1.5 step "Delete" Delete; W=1 step "plain y" y; W=1.5 step "Alt+Y" alt+y; $R in 'ls ~/Desktop | grep -c note'
k ctrl+z; sleep 2; $R in 'ls ~/Desktop | grep -c note'
$R bg paneless-mspaint; sleep 6; say paint; k alt; sleep .5; shot q2; k Right; sleep .2; k Down; sleep .6; say "alt right down"; k Escape; k Escape; k alt+F4; sleep 1
W=1 step "Win+D nothing open" super+d; W=1 step "Win+D again" super+d
