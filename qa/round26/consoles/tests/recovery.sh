#!/bin/bash
# Services > Recovery, "Run a File", as root in a test machine with a user 1000 (about 40 s): n restarts, then the file once, with that user's rights.
H=/usr/local/libexec/paneless-admintools-helper; HOME1=$(getent passwd 1000 | cut -d: -f6); U=/etc/systemd/system/watchtest.service
printf '[Unit]\nDescription=Print Watcher Test\n[Service]\nExecStart=/bin/sh -c "sleep 2; exit 3"\n' > $U
printf '#!/bin/sh\n(id -u; for a; do echo "[$a]"; done) > ~/ran.txt\n' > $HOME1/onfail.sh; chown 1000 $HOME1/onfail.sh; chmod 755 $HOME1/onfail.sh; systemctl daemon-reload
PKEXEC_UID=0 $H service-recovery watchtest.service 1 1 0 run yes /bin/true 2>/dev/null && echo "FAIL: ran as the system"
for n in 0 1 2; do
  rm -f $HOME1/ran.txt; systemctl stop watchtest; PKEXEC_UID=1000 $H service-recovery watchtest.service $n 1 0 run yes $HOME1/onfail.sh 'a b' '$HOME;id'; systemctl reset-failed watchtest
  systemctl start watchtest; for i in $(seq 15); do sleep 1; [ -e $HOME1/ran.txt ] && break; done; sleep 1
  [ "$(tr '\n' ' ' < $HOME1/ran.txt)" = "1000 [a b] [\$HOME;id] [/fail=$((n + 1))] " ] && echo "n=$n PASS" || { echo "n=$n FAIL"; cat $HOME1/ran.txt; }
done
rm -rf $U $U.d $HOME1/onfail.sh $HOME1/ran.txt /etc/paneless/service-recovery.json; systemctl daemon-reload
