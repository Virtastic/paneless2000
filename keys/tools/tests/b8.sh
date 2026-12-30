. $P/keys/tools/lib.sh
drag() { xdotool mousemove $1 $2; sleep .15; xdotool mousedown $5; sleep .1; for i in 1 2 3 4 5 6 7 8; do xdotool mousemove $(( $1 + ($3-$1)*i/8 )) $(( $2 + ($4-$2)*i/8 )); sleep .06; done; sleep .4; xdotool mouseup $5; sleep 1.2; }
ls_() { $R in 'cd ~/"My Documents"; for d in . Beta ../Desktop; do echo -n "$d: "; ls -p $d | grep -v "/\|\.desktop$" | tr "\n" " "; done'; echo; }
$R in 'cd ~/"My Documents"; mkdir -p Alpha Beta Gamma; echo 1 > one.txt; echo 2 > two.txt; echo d > ~/Desktop/note.txt'
$R bg 'paneless-explorer "$HOME/My Documents"'; sleep 5
drag 879 387 654 387 3; say "right-drag one onto Beta"; k c; sleep 1.5; ls_
drag 51 405 700 640 3; say "right-drag from desktop"; k c; sleep 1.5; ls_
echo "== undo history from the desktop"; clk 640 960; k n; sleep .3; k F2; sleep .5; xdotool type --delay 40 memo; k Return; sleep 1.5; ls_; k ctrl+z; sleep 1.5; ls_; k ctrl+z; sleep 2; ls_; k ctrl+z; sleep 2; ls_
echo "== G23: Alt alone in every menu bar"
g() { n=$1; $R bg "$2"; sleep ${3:-5}; a=$(st); k alt; sleep .6; shot G$n; k Right; sleep .3; k Down; sleep .6; b=$(st); shot H$n; k Escape; k Escape; sleep .3; k alt; sleep .3; k alt; sleep .4; shot I$n; echo "$n: ${a%%|*} -> after Alt,Right,Down: popups=${b##*popups=}"; k alt+F4; sleep 1; k n; sleep .6; }
g 1 'paneless-explorer "$HOME/My Documents"'; g 2 paneless-notepad; g 3 paneless-wordpad; g 4 paneless-calc; g 5 paneless-taskmgr; g 6 paneless-paint; g 7 'paneless-regedit || regedit'; g 8 paneless-mplayer2; g 9 'paneless-claude'
