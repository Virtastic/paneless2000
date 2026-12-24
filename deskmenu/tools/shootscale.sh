#!/bin/bash
# shootscale.sh K OUTDIR: arrange by name, turn Auto Arrange on (to show a tick), then grab every menu with
# coordinates multiplied by K (run after `tools/run.sh start K`; at K=2 use RES=2048x1536 + a 2048x1536 xrandr mode)
cd "$(dirname "$0")/.."; R=tools/run.sh; K=$1; O=$2; mkdir -p $O
m() { echo $(( $1 * K )); }
$R x xdotool mousemove $(m 600) $(m 400) click 3; sleep 0.8; $R x xdotool key i; sleep 0.5; $R x xdotool key n; sleep 1.5
$R x xdotool mousemove $(m 600) $(m 400) click 3; sleep 0.8; $R x xdotool key i; sleep 0.5; $R x xdotool key a; sleep 1.5
shot() { # name x y [hover-x hover-y]
  $R x xdotool mousemove $(m $2) $(m $3) click 3; sleep 0.9
  [ -n "$4" ] && { $R x xdotool mousemove $(m $4) $(m $5); sleep 1; }
  $R shot $O/$1.png; $R x xdotool key Escape; sleep 0.2; $R x xdotool key Escape; sleep 0.3
  $R x xdotool mousemove $(m 900) $(m 700) click 1; sleep 0.3
}
shot desktop 400 200
shot desktop-active 400 200 440 210
shot desktop-arrange 400 200 440 236
shot desktop-new 400 200 440 330
shot mycomputer 49 115
shot file-sendto 49 530 100 580
