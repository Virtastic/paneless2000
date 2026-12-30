#!/bin/bash
# As root in a throw-away machine: the order from another computer (Samba's client), without really switching off: systemctl's poweroff is replaced by a mark
F=0; say() { if [ "$2" = 0 ]; then echo "PASS $1"; else echo "FAIL $1"; F=1; fi; }
H=/usr/local/libexec/paneless-share-helper; O=/run/paneless-shutdown/order.json; PW=$(head -c 9 /dev/urandom | base64 | tr -d /+=)
useradd -m rita 2>/dev/null; useradd -m otto 2>/dev/null; printf 'rita:%s\notto:%s\n' "$PW" "$PW" | chpasswd
ask() { PKEXEC_UID=$(id -u "$1") $H 2>&1; }; order() { u=$1; shift; printf 'username = %s\npassword = %s\n' "$u" "$PW$BAD" | net rpc "$@" -S 127.0.0.1 -A /dev/stdin 2>&1; }
! systemctl is-active -q smbd; say "nothing listens before somebody has the right" $?
echo '{"do":"remote-shutdown","accounts":["rita"]}' | ask rita | grep -q "no network password"; say "a user without a network password is refused" $?
for b in '["root"]' '["a;b"]' '"rita"' '["rita","rita"]' '[1]' '["X\\nobody"]'; do echo '{"do":"remote-shutdown","accounts":'"$b"'}' | ask rita >/dev/null && { say "bad list $b" 1; }; done; say "bad lists are refused" 0
echo '{"do":"many","jobs":[{"do":"account","password":"'$PW'"}]}' | ask otto; echo '{"do":"remote-shutdown","accounts":["rita"],"password":"'$PW'"}' | ask rita; say "rita gets the right" $?
[ "$(net sam rights list SeRemoteShutdownPrivilege 2>/dev/null | wc -l)" = 1 ]; say "she alone has it" $?
systemctl is-active -q smbd && testparm -s 2>/dev/null | grep -q "shutdown script = /usr/local"; say "the service runs, without a share" $?
order otto shutdown -t 60 | grep -qi "fail\|denied"; say "otto (password, no right) is refused" $?; [ ! -e $O ]; say "and nothing was ordered" $?
BAD=x order rita shutdown -t 60 | grep -qi "LOGON_FAILURE"; say "a wrong password is refused" $?
order rita shutdown -t 5 -r -C "a'; touch /tmp/hacked; '"; [ -e $O ] && python3 -c "
import json,time; d=json.load(open('$O')); print(d); assert d['restart'] and not d['force'] and d['user']=='rita' and 25<d['at']-time.time()<31"; say "rita's order: restart, at least 30 seconds" $?
[ ! -e /tmp/hacked ]; say "her text runs no command" $?
systemctl is-active -q paneless-remote-shutdown.timer; say "timer" $?
order rita abortshutdown; sleep 1; [ ! -e $O ] && ! systemctl is-active -q paneless-remote-shutdown.timer; say "taken back" $?
echo '{"do":"remote-shutdown","accounts":[]}' | ask rita; ! systemctl is-active -q smbd && ! testparm -s 2>/dev/null | grep -q "shutdown script"; say "right taken away: the service stops" $?
net sam rights list SeRemoteShutdownPrivilege 2>&1 | grep -q rita; [ $? = 1 ]; say "and Samba has forgotten it" $?
for u in rita otto; do smbpasswd -x $u >/dev/null 2>&1; userdel -r $u 2>/dev/null; done
python3 - <<'P'
import json; p='/etc/samba/shares.json'; d=json.load(open(p)); d['accounts']=[a for a in d['accounts'] if a not in ('rita','otto')]; json.dump(d,open(p,'w'),indent=1)
P
exit $F
