# as root: wa.sh stock|ours : all test programs -> /tmp/wa-<which>/<arch>-<exe>-<test>.log, summary /root/wa-<which>.txt
L=/usr/lib/x86_64-linux-gnu/wine; w=$1; mkdir -p /tmp/wa-$w; chmod 777 /tmp/wa-$w; cd /home/test; [ -d wt ] || { curl -s http://10.0.2.2:8160/traces/wt.tgz | tar xz; chown -R test: wt; }
if [ $w = stock ]; then dpkg -r wine-paneless-look; else dpkg -i /root/look2.deb 2>/dev/null || { curl -s http://10.0.2.2:8160/traces/look2.deb -o /root/look2.deb; dpkg -i /root/look2.deb; }; fi 2>&1 | tail -2
cat > /tmp/wa-$w/run.sh <<Y
eval "\$(/usr/lib/paneless/wine/paneless-wine env)"; export WINEPREFIX=/home/test/.wa-$w WINEDEBUG=-all DISPLAY=:0; export WINETEST_PLATFORM=wine
$L/wineserver -k; WINEPREFIX=/home/test/.wine $L/wineserver -k; rm -rf /home/test/.wa-$w; wineboot -u >/dev/null 2>&1; $L/wineserver -w; mkdir -p \$WINEPREFIX/drive_c/t; cd \$WINEPREFIX/drive_c/t
for a in 64 32; do for e in /home/test/wt/\$a/*.exe; do b=\$(basename \$e _test.exe); for t in \$(timeout 30 wine \$e --list 2>/dev/null | tr -d '\r' | sed 1d); do
  timeout 60 wine \$e \$t > /tmp/wa-$w/\$a-\$b-\$t.log 2>&1; r=\$?; echo "\$a \$b \$t rc=\$r \$(tr -d '\r' < /tmp/wa-$w/\$a-\$b-\$t.log | grep -a 'tests executed' | sed 's/.*as flaky, //;s/, .*//' | tail -1)"; [ \$r = 124 ] && $L/wineserver -k; done; done; done
$L/wineserver -k; echo WADONE
Y
asuser "bash /tmp/wa-$w/run.sh" > /root/wa-$w.txt 2>&1
