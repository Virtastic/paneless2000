systemd-run -q --unit=annasess -p User=anna -p PAMName=login -p TTYPath=/dev/tty5 -p StandardInput=tty -p Type=simple bash -c 'n=0; while sleep 1; do n=$((n+1)); echo $n > /tmp/anna.n; done'
mkdir -p /mnt/r; mountpoint -q /mnt/r || mount -t tmpfs -o size=1000m t /mnt/r; head -c 200M /dev/urandom > /mnt/r/x; (cd /mnt/r; sha256sum x > x.sum)
head -c 100M /dev/urandom > /var/tmp/y; sha256sum /var/tmp/y > /var/tmp/y.sum
sleep 2; pgrep -f winemine.exe | tail -n 1 > /tmp/wine.pid; pgrep -u test -f notepad | head -n 1 > /tmp/note.pid; loginctl list-sessions --no-legend | cat
