#!/bin/bash
# shots.sh before|after OUTDIR : drive Explorer / Open dialog / Run / games dialog in the filedlg Xvfb
# harness (filedlg/tools/run.sh, instance $NAME) and save screenshots. The "after" instance must be
# started with EXTRA_BINDS that put the staged patched files at /tmp/st (see winpaths/INTEGRATION.md).
V=$1; O=$2; mkdir -p "$O"
P="$(cd "$(dirname "$0")/../.." && pwd)"
R(){ "$P/filedlg/tools/run.sh" "$@"; }
if [ "$V" = after ]; then
  ENV="MENT2K_EXPLORER_LIB=/tmp/st/explorer MENT2K_EXPLORER_DIR=/tmp/st/explorer MENT2K_DRIVE_C=/tmp/st/drivec"
  LIB=/tmp/st/explorer SM=/tmp/st/sm-after GAME=/tmp/st/game-after
else
  ENV="MENT2K_EXPLORER_LIB=/tmp/x/explorer"; LIB=/tmp/x/explorer SM=/tmp/st/sm-before GAME=/tmp/st/game-before
fi
H=$(cat "${S:-/tmp/ment2k-scratch}/fdt-$NAME/display" 2>/dev/null)
HD=/tmp/ment2k-scratch/fdt-$NAME/home
mkdir -p "$HD/My Documents/Projects" "$HD/.config/ment2k" "$HD/Games/Role-Playing/Fallout 2"
echo hi > "$HD/My Documents/Projects/a.txt"; : > "$HD/My Documents/report.txt"
printf '["/home/User/My Documents/Projects/a.txt", "/home/User/My Documents/report.txt", "/usr/share/doc/readme.txt"]' > "$HD/.config/ment2k/filedlg-mru.json"
addr(){ R x xdotool mousemove 500 211 click 1; sleep .3; R x xdotool key End shift+Home BackSpace
        R x xdotool type --delay 5 "$1"; R x xdotool key Return; sleep 2; R shot "$O/$2.png"; R x xdotool key Escape; }
R cmd "env $ENV python3 $LIB/explorer.py '/home/User/My Documents/Projects' >/tmp/t/exp.log 2>&1 &"; sleep 5
R shot "$O/exp-mydocs.png"
addr '/usr/bin' exp-usrbin
addr '%USERPROFILE%\My Documents' exp-envvar
R x xdotool key Return; sleep .5
addr 'c:\winnt\system32' exp-winnt
R x xdotool key Return; sleep .5
addr '/home/User/My Documents/Projects' exp-unix
R cmd "pkill -f [e]xplorer.py"; sleep 1
# Open dialog: File name history drop-down
R cmd "env $ENV /usr/local/lib/ment2k/filedlg/ment2k-filedlg --mode open --title Open >/tmp/t/out.txt 2>/tmp/t/err.txt &"; sleep 4
R x xdotool mousemove 656 498 click 1; sleep 1; R shot "$O/fd-mru.png"
R x xdotool key Escape; sleep .3
R x xdotool mousemove 540 498 click 1; R x xdotool type --delay 5 '%USERPROFILE%\My Documents\Projects\a.txt'; R x xdotool key Return; sleep 1.5
R shot "$O/fd-typed.png"; cp "/tmp/ment2k-scratch/fdt-$NAME/out.txt" "$O/fd-typed.out" 2>/dev/null
R cmd "pkill -f [m]ent2k-filedlg"; sleep .5
# Run dialog
R cmd "env $ENV python3 $SM --run >/tmp/t/run.log 2>&1 &"; sleep 3
R x xdotool type --delay 5 'C:\WINNT\system32'; sleep .5; R x xdotool key Return; sleep 4
R shot "$O/run-winnt.png"
R cmd "pkill -f [e]xplorer.py; pkill -f [s]m-"; sleep 1
# games: "copy your game files" dialog (zenity fallback; yad is not in the harness rootfs)
R cmd "cd /tmp && HOME=/home/User MENT2K_WINCMD=/tmp/st/cmd/wincmd bash -c 'source <(sed -n \"/^say()/,/^busy()/p\" $GAME); DLG=zenity; DATA=\"/home/User/Games/Role-Playing/Fallout 2\"; root=/media/User/FALLOUT2; NAME=\"Fallout 2\"; . /dev/stdin <<<\"\$(sed -n \"/^import_cd_setup()/,/^}/p\" $GAME | sed -n \"/msg info/p\")\"' >/tmp/t/game.log 2>&1 &"; sleep 3
R shot "$O/game-msg.png"
R cmd "pkill zenity"
