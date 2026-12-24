#!/bin/bash
# a real CUPS server as an ordinary user inside the harness, with one printer whose backend fails: cups.sh start|print|reason
D=/tmp/cups; export CUPS_SERVER=$D/cups.sock
case $1 in
start) mkdir -p $D/{etc/ppd,etc/ssl,spool/tmp,cache,run/certs,log,bin/backend}; cp -r /usr/lib/cups/* $D/bin/ 2>/dev/null
  printf '#!/bin/sh\n[ $# = 0 ] && { echo "direct bad \\"HP LaserJet 1100\\" \\"HP LaserJet 1100\\""; exit 0; }\n[ -f /tmp/cups/paper ] && { echo "STATE: +media-empty-error" >&2; sleep 6; exit 0; }\necho "ERROR: The printer did not respond." >&2; exit 4\n' > $D/bin/backend/bad; chmod 700 $D/bin/backend/bad
  printf 'Listen %s/cups.sock\nLogLevel debug\nDefaultAuthType None\nWebInterface No\n<Location />\nOrder allow,deny\nAllow all\n</Location>\n<Policy default>\nJobPrivateAccess all\nJobPrivateValues none\nSubscriptionPrivateAccess all\nSubscriptionPrivateValues none\n<Limit All>\nOrder deny,allow\n</Limit>\n</Policy>\n' $D > $D/etc/cupsd.conf
  printf 'User User\nGroup User\nSystemGroup User\nFileDevice Yes\nAccessLog %s/log/access\nErrorLog %s/log/error\nPageLog %s/log/page\nServerRoot %s/etc\nServerBin %s/bin\nRequestRoot %s/spool\nTempDir %s/spool/tmp\nCacheDir %s/cache\nStateDir %s/run\n' $D $D $D $D $D $D $D $D $D > $D/etc/cups-files.conf
  exec cupsd -f -c $D/etc/cupsd.conf -s $D/etc/cups-files.conf;;
add) lpadmin -p HP-LaserJet-1100 -v bad:/x -E -o printer-error-policy=abort-job 2>&1; lpstat -p 2>&1;;
print) echo hello > "/tmp/Letter.txt"; lp -d HP-LaserJet-1100 /tmp/Letter.txt 2>&1; sleep 2; lpstat -p; tail -n 3 $D/log/error;;
applet) exec system-config-printer-applet --debug;;
esac
