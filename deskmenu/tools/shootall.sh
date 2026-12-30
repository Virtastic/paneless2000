#!/bin/bash
# right-click every desktop item in the harness and save the menus (tools/run.sh start first)
cd "$(dirname "$0")/.."; R=tools/run.sh; O=${1:-/tmp/paneless-scratch/dmshots}; mkdir -p $O
shot() { # name x y [hover-x hover-y]
  $R x xdotool mousemove $2 $3 click 3; sleep 0.8
  [ -n "$4" ] && { $R x xdotool mousemove $4 $5; sleep 0.9; }
  $R shot $O/$1.png; $R x xdotool key Escape; sleep 0.2; $R x xdotool key Escape; sleep 0.3
  $R x xdotool mousemove 900 700 click 1; sleep 0.3
}
shot mycomputer 49 528
shot mydocs 49 450
shot network 49 365
shot recycle 49 280
shot ie 49 200
shot file 49 110
shot folder 49 30
shot desktop 400 200
shot desktop-active 400 200 440 210
shot desktop-arrange 400 200 440 236
shot desktop-new 400 200 440 330
shot file-sendto 49 110 100 160
