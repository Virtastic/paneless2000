#!/bin/bash
# fs_try.sh WORKDIR: offlinefs alone, two plain folders as server and cache
F=$(cd "$(dirname "$0")/../rootfs/offline/rootfs/usr/lib/paneless/offline" && pwd)/offlinefs; [ -x "$F" ] || F=/usr/lib/paneless/offline/offlinefs
W=$(mktemp -d -p "$1"); cd "$W"; mkdir net live cache tmp; echo hello >live/a.txt; echo hello >cache/a.txt; mkdir live/dir cache/dir
setfattr -n user.offline.pin -v 1 cache; setfattr -n user.offline.pin -v 1 cache/dir
setfattr -n user.offline.base -v "$(stat -c '%s %Y' live/a.txt)" cache/a.txt
mkfifo cmd; "$F" net <cmd >ev 2>err & exec 3>cmd
n=0; bad=0; ok() { if [ "$2" = "$3" ]; then n=$((n+1)); else bad=$((bad+1)); echo "FAILED $1: [$2] [$3]"; fi; }
echo "share 1 srv docs $W/live $W/cache $W/tmp $W/journal 0" >&3; sleep .5; echo "on 1 0" >&3; sleep .3
ok tree "$(ls net) $(ls net/srv) $(ls net/SRV/DOCS | tr '\n' ' ')" "srv docs a.txt dir "
echo changed >net/srv/docs/a.txt; sleep .2; ok online "$(cat live/a.txt)$(cat cache/a.txt)" changedchanged; ok mirror "$(getfattr --only-values -n user.offline.dirty cache/a.txt)" 2
echo new >net/srv/docs/dir/n.txt; sleep .2; ok new "$(cat live/dir/n.txt)$(cat cache/dir/n.txt)" newnew
exec 5>net/srv/docs/dir/long.txt; echo one >&5
echo "off 1" >&3; sleep .3; ok same_path "$(cat net/srv/docs/a.txt)" changed
mv live gone; mkdir live
echo two >&5; exec 5>&-; sleep .3; echo "open file went on: $(cat gone/dir/long.txt | tr '\n' ' ') / $(tr '\n' ' ' <cache/dir/long.txt)"
echo off1 >net/srv/docs/a.txt; ok offline "$(cat cache/a.txt) $(getfattr --only-values -n user.offline.dirty cache/a.txt)" "off1 1"
echo doc >net/srv/docs/x.tmp; mv net/srv/docs/x.tmp net/srv/docs/a.txt; ok safe_save "$(cat net/srv/docs/A.TXT)" doc
rm net/srv/docs/dir/n.txt; mkdir net/srv/docs/newdir; mv net/srv/docs/newdir net/srv/docs/renamed; ok dir "$(ls cache | tr '\n' ' ')" "a.txt dir renamed "
mv net/srv/docs/dir net/srv/docs/dir2 2>/dev/null; ok refuse_dir "$(ls -d cache/dir*)" cache/dir
echo x >"net/srv/docs/bad:name" 2>/dev/null; ok badname "$(ls cache | grep -c bad)" 0
python3 -c "import os;os.rename('net/srv/docs/renamed','net/srv/docs/RENAMED')"; ok case "$(ls cache | tr '\n' ' ')" "a.txt dir RENAMED "
python3 -c "
import mmap;f=open('net/srv/docs/a.txt','r+b');m=mmap.mmap(f.fileno(),0);m[0:1]=b'D';m.flush();f.close()" ; ok mmap "$(cat cache/a.txt)" Doc
echo "on 1 0" >&3; sleep .2; tail -n1 ev; cat journal; ok trouble "$(grep -c trouble ev)" 0
exec 3>&-; sleep 1; ok unmounted "$(ls net | wc -l)" 0; cat err; echo "$n ok, $bad failed"
