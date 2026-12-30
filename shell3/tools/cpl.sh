# cpl.sh out.png 'Title' command... : reopen a Control Panel sheet and photograph it (source lib.sh first)
cplshot() { local out=$1 title=$2; shift 2; sbkill paneless-cpl; : > $O/t-s3/cmd.log; "$FD/tools/run.sh" cmd "$*"; sleep 3.5; "$FD/tools/run.sh" win "$title" $out; grep -v "^$\|Warn\|WARN\|_Gtk_main" $O/t-s3/cmd.log | tail -12; }
# inwin 'Title' : find a sheet; clk x y : click at client coordinates; xf 'shell line' : run in the harness, print output
inwin() { W=$(xd search --name "$1" | tail -1); eval $(xd getwindowgeometry --shell $W | grep "^[XY]="); }
clk() { xd mousemove $((X+$1)) $((Y+$2)) click ${3:-1}; sleep .25; }
xf() { : > $O/t-s3/cmd.log; "$FD/tools/run.sh" cmd "$*"; sleep .9; grep -v "^$\|Warn\|WARN" $O/t-s3/cmd.log | tail -${N:-14}; }
# opencpl 'Title' command... : restart a sheet and wait for its window
opencpl() { local t=$1 i; shift; sbkill paneless-cpl; sleep 1; "$FD/tools/run.sh" cmd "$*"; for i in {1..30}; do sleep .5; xd search --onlyvisible --name "$t" 2>/dev/null | grep -q . && break; done; sleep .8; inwin "$t"; }
