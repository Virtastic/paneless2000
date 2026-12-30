# usage: after.sh OUTDIR   (harness running): one window shot per folder
. /path/to/paneless2000/shellfolders/tools/lib.sh
O=$1; mkdir -p $O
closeall() { for w in $(xprop -root _NET_CLIENT_LIST | sed 's/.*# //; s/,//g'); do xprop -id $w WM_CLASS | grep -q "xfdesktop\|[Pp]anel" || xdotool windowclose $w; done; sleep 0.8; }
win() { local id=$(xdotool getactivewindow) X Y WIDTH HEIGHT l r t b; eval "$(xdotool getwindowgeometry --shell $id | grep -v WINDOW)"
  read -r l r t b <<<"$(xprop -id $id _NET_FRAME_EXTENTS | sed 's/.*= //; s/,//g')"; import -window root -crop $((WIDTH+l+r))x$((HEIGHT+t+b))+$((X-l))+$((Y-t)) +repage $O/$1.png; }
$R in 'rm -f /tmp/t/cups.json /tmp/t/systemctl.json; rm -rf ~/.config/systemd/user ~/.local/share/paneless/tasks; PYTHONDONTWRITEBYTECODE=1 PATH=/tmp/k/fakecups:$PATH python3 -c "
import sys; sys.path.insert(0, \"/usr/lib/paneless\"); import schedtasks as s
D=s.DEFAULTS
s.save(dict(D,name=\"Disk Cleanup\",run=\"paneless-cleanmgr\",kind=\"weekly\",days=[0],time=\"02:00\",start=\"2026-12-22\",creator=\"User\"))
s.save(dict(D,name=\"Backup\",run=\"paneless-ntbackup\",kind=\"monthly\",day=1,time=\"21:00\",start=\"2026-12-22\",creator=\"User\"))"'
cp $HERE/fakedrives/drives.sample $T/drives.json; mkdir -p $T/usb
closeall; $R bg '/tmp/k/exp.sh --'; sleep 3
for v in printers ncpa fonts tasks; do $R bg "PANELESS_NET_MOCK=1 paneless-explorer shell:$v"; sleep 3.5; win $v; closeall; done
$R bg 'paneless-cpl hdwwiz'; sleep 3; win hdwwiz-welcome; k Return; sleep 1; win hdwwiz-task; closeall
$R bg '/tmp/k/exp.sh PANELESS_EXPLORER_DIR=/tmp/k/fakedrives -- mycomputer'; sleep 5; win mycomputer; closeall
$R bg '/tmp/k/exp.sh -- trash:///'; sleep 5; win recycle
[ "$2" = more ] || exit 0
closeall; $R bg 'PATH=/tmp/k/fakecups:$PATH paneless-cpl2 taskwizard'; sleep 3; win taskwiz-welcome; k Return; sleep 1; k Down; k Return; sleep 1; k alt+n; sleep 1; win taskwiz-daily; closeall
$R bg 'paneless-cpl2 fontview "$(fc-match -f %{file} Arial)"'; sleep 3; win fontview; closeall
$R bg 'PATH=/tmp/k/fakecups:$PATH paneless-cpl2 taskprops user paneless-task-backup'; sleep 3; win taskprops-task; k ctrl+Next; sleep 1; win taskprops-schedule; k ctrl+Next; sleep 1; win taskprops-settings; closeall
$R bg 'PATH=/tmp/k/fakecups:$PATH paneless-cpl2 taskwizard'; sleep 3; k Return; sleep 1; k Down; k Return; sleep 1; win taskwiz-name; closeall
