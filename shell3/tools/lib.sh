xd() { "$FD/tools/run.sh" x xdotool "$@"; }
shot() { "$FD/tools/run.sh" shot "$1"; }
hover() { xd mousemove $(( $1 - 3 )) $2; sleep .2; xd mousemove $1 $2; sleep ${3:-1}; }
openstart() { "$FD/tools/run.sh" cmd 'paneless-startmenu --show'; sleep 1.5; }
sbkill() { for k; do "$FD/tools/run.sh" cmd "pkill -f '[${k:0:1}]${k:1}'"; done; sleep .4; }   # inside the harness only (its own pid namespace)
put() { "$FD/tools/run.sh" cmd 'cd /tmp/fd/work; for f in $(find . -path "*/rootfs/*" -type f); do cp "$f" "/${f#*/rootfs/}"; done'; sleep .5; }
