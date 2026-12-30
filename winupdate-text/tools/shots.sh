#!/bin/bash
# shots.sh OUTDIR SCALE [WUROOT] [views...]: photographs every view of the Windows Update window (needs tools/run.sh)
H=$(cd "$(dirname "$0")" && pwd); P=$(cd "$H/../.." && pwd); O=$1; SC=$2; export WUROOT=${3:-$P/winupdate}; shift 3
S=/tmp/paneless-scratch; export NAME=${NAME:-wtshot$SC}; export EXTRA_BINDS="--ro-bind $H /tmp/wt $XBINDS"; T=$S/wt/run-$NAME
[ $SC = 2 ] && export RES=${RES:-2400x1600} || export RES=${RES:-1024x768}
mkdir -p $O; $H/run.sh start $SC >/dev/null
# Xvfb calls its monitor 1280x1024 whatever the screen is, and windows are sized by the monitor: tell the truth
[ -n "$SMALL" ] || DISPLAY=$(cat $T/display) xrandr --setmonitor lcd ${RES%x*}/330x${RES#*x}/220+0+0 screen >/dev/null; sleep .5
go() { printf '%s\n' "$1" > $T/go; for i in $(seq 60); do [ -e $T/go ] || break; sleep .05; done; sleep ${2:-.6}; }
# move the window to 100,60 (logical) so the frame is visible; pointer in the corner
$H/run.sh cmd "PANELESS_WU_CHECK=600000 MOCK_STEP=40 /tmp/wt/mock-run ${MOCK:-ok}"
for i in $(seq 40); do W=$($H/run.sh x xdotool search --name 'Microsoft Internet Explorer' 2>/dev/null | tail -1); [ -n "$W" ] && break; sleep .25; done
sleep 1; $H/run.sh x xdotool mousemove 1 1
shot() { $H/run.sh shot $O/$1-${SC}x.png; }
V=${*:-checking welcome scanning pick critical windows driver review history personalize support about busy complete}
has() { case " $V " in *" $1 "*) return 0;; esac; return 1; }
has checking && shot checking
go "a.show('welcome')"; has welcome && shot welcome
go "a.scan()" .7; has scanning && shot scanning
for i in $(seq 80); do go "open('/tmp/t/state','w').write(a.state)" .15; [ "$(cat $T/state)" = done ] && break; done; sleep .5
for v in pick critical windows driver review history personalize support about; do has $v && { go "a.show('$v')" .7; shot $v; }; done
has busy && { go "a.show('review')"; go "a.install()" 2.2; shot busy; for i in $(seq 100); do go "open('/tmp/t/state','w').write(str(a.page))" .2; [ "$(cat $T/state)" = complete ] && break; done; sleep .6; shot complete; }
$H/run.sh stop
