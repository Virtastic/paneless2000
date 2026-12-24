#!/bin/bash
# private cupsd for the harness (runs as the ordinary user, port 8631, no real printer): queues "Printer" and "HPLaser"
# print into /tmp/t/prn-*.ps
C=/tmp/t/cups; rm -rf $C; mkdir -p $C/{etc/ppd,spool/tmp,cache,log,state,run}
cat > $C/etc/cupsd.conf <<X
Listen 127.0.0.1:8631
LogLevel info
DefaultAuthType None
WebInterface No
<Location />
  Order allow,deny
  Allow all
</Location>
<Location /admin>
  Order allow,deny
  Allow all
</Location>
<Policy default>
  JobPrivateAccess all
  JobPrivateValues none
  <Limit All>
    Order allow,deny
    Allow all
  </Limit>
</Policy>
X
cat > $C/etc/cups-files.conf <<X
FileDevice Yes
User User
Group User
SystemGroup User
ServerRoot $C/etc
RequestRoot $C/spool
TempDir $C/spool/tmp
CacheDir $C/cache
StateDir $C/run
AccessLog $C/log/access_log
ErrorLog $C/log/error_log
PageLog $C/log/page_log
X
/usr/sbin/cupsd -c $C/etc/cupsd.conf -s $C/etc/cups-files.conf
sleep 1
export CUPS_SERVER=127.0.0.1:8631
lpadmin -p Printer -E -v file:/tmp/t/prn-1.ps -m raw -D "Test Printer" ; lpadmin -d Printer
lpadmin -p HPLaser -E -v file:/tmp/t/prn-2.ps -m drv:///sample.drv/laserjet.ppd -D "HP LaserJet"
lpstat -p -d
