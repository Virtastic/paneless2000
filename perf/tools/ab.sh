#!/bin/bash
# Alternating before/after time-to-first-window in ONE harness, on 4 efficiency cores (2.x GHz class, the closest thing to
# a Kaby Lake Y here). usage: ab.sh BEFORE_LAYER AFTER_LAYER RUNS OUT [file with commands]
S=/tmp/ment2k-scratch; export NAME=ab LAYER=$1; R="$(dirname "$0")/run.sh"; D=$S/perf/run-$NAME; CPUS=${CPUS:-28-31}
export EXTRA_BINDS="--ro-bind $1 /tmp/layers/before --ro-bind $2 /tmp/layers/after"
$R start $SCALE >/dev/null; $R cmd 'exec xfsettingsd'; sleep 1.5
if [ -n "$5" ]; then cp "$5" $D/cmds; else cat > $D/cmds <<E3
/usr/bin/zenity --info --text=hi
mousepad
ment2k-explorer mycomputer
ment2k-explorer mydocs
ment2k-startmenu --run
ment2k-taskmgr
ment2k-cpl system
ment2k-cpl mouse
ment2k-cpl2 display
ment2k-cpl2 timedate
ment2k-calc
ment2k-cmd
ment2k-notepad
regedit
ment2k-search
E3
fi
cat > $D/list.sh <<E2
export AB=1
AB= taskset -c $CPUS python3 /tmp/pf/ttfw.py 1 -- /usr/bin/zenity --info --text=warmup >/dev/null
while read -r l; do taskset -c $CPUS python3 /tmp/pf/ttfw.py $3 -- \$l; done < /tmp/t/cmds
echo LISTDONE
E2
rm -f $D/ttfw.txt; $R cmd 'bash /tmp/t/list.sh > /tmp/t/ttfw.txt 2>&1'
for i in $(seq 560); do grep -q LISTDONE $D/ttfw.txt 2>/dev/null && break; sleep 1; done
grep -v LISTDONE $D/ttfw.txt | tee "$4"; $R stop
