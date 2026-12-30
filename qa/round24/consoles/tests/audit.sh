#!/bin/bash
# As root in a test machine: what paneless-audit-helper records, and what it refuses.  User: test
H=/usr/local/libexec/paneless-audit-helper; U=test; D=/home/$U/audited; F=0
say() { if [ "$2" = 0 ]; then echo "PASS $1"; else echo "FAIL $1"; F=1; fi; }
u() { runuser -u $U -- "$@"; }
set_() { printf '%s' "$1" | $H; }
ev() { sleep 1.5; journalctl -q -o json --since "@$T" W2K_LOG=sec | python3 -c '
import json,sys
for l in sys.stdin:
    e=json.loads(l); print(e["W2K_EVENT"], e["W2K_TYPE"], e["W2K_USER"], e.get("W2K_OBJECT"), hex(int(e.get("W2K_ACCESS","0"))))'; }
t() { sleep 1.1; T=$(date +%s.%N); }
cp -a /etc/paneless/audit.json /tmp/audit.keep 2>/dev/null; P=$(cat /etc/paneless/audit-policy 2>/dev/null || echo 2)
rm -rf "$D"; u mkdir -p "$D/sub dir"; u bash -c "echo one > '$D/a.txt'; echo two > '$D/sub dir/b c.txt'"; echo secret > "$D/root.txt"; chmod 600 "$D/root.txt"
systemctl is-active -q paneless-audit; [ $? != 0 ]; say "nothing runs before anything is set" $?
E1='{"who":"Everyone","type":3,"mask":983551,"scope":49,"only":false}'
set_ '{"do":"policy","value":3}'; say "policy" $?
set_ "{\"do\":\"set\",\"path\":\"$D\",\"protected\":false,\"entries\":[{\"who\":\"Everyone\",\"type\":3,\"mask\":65543,\"scope\":49,\"only\":false}],\"reset\":false}"; say "entry set" $?
systemctl is-active -q paneless-audit; say "service runs" $?
[ "$(stat -c '%a %U %G' /etc/paneless/audit.json)" = "640 root sudo" ]; say "entries for administrators only" $?
t; u cat "$D/a.txt" >/dev/null; ev | grep -q "560 success 1000 $D/a.txt 0x1"; say "read" $?
t; u bash -c "echo x >> '$D/sub dir/b c.txt'"; ev | grep -q "560 success 1000 $D/sub dir/b c.txt 0x4"; say "append in a folder below" $?
t; u bash -c "echo x > '$D/new.txt'"; O=$(ev); grep -q "$D/new.txt 0x2" <<<"$O" && grep -q "$D 0x2" <<<"$O"; say "a new file" $?
t; u cat "$D/root.txt" 2>/dev/null; ev | grep -q "560 failure 1000 $D/root.txt 0x1"; say "refused" $?
t; u rm "$D/new.txt"; ev | grep -q "560 success 1000 $D/new.txt 0x10000"; say "delete" $?
t; u bash -c "cd '$D' && cat 'sub dir/../a.txt'" >/dev/null; ev | grep -q "$D/a.txt 0x1"; say "relative name" $?
t; u cat /home/$U/.profile >/dev/null; [ -z "$(ev)" ]; say "nothing about other files" $?
t; u ls -l "$D" >/dev/null; ! ev | grep -q 0x80; say "a right that is not in the entry" $?
set_ "{\"do\":\"set\",\"path\":\"$D/sub dir\",\"protected\":true,\"entries\":[],\"reset\":false}"
t; u cat "$D/sub dir/b c.txt" >/dev/null; [ -z "$(ev)" ]; say "a folder that takes nothing from above" $?
set_ "{\"do\":\"set\",\"path\":\"$D\",\"protected\":false,\"entries\":[{\"who\":\"group:sudo\",\"type\":1,\"mask\":1,\"scope\":54,\"only\":true}],\"reset\":true}"
grep -q "sub dir" /etc/paneless/audit.json; [ $? = 1 ]; say "reset takes the entries below away" $?
t; u cat "$D/a.txt" >/dev/null; ev | grep -q "$D/a.txt 0x1"; say "member of a group" $?
t; u cat "$D/sub dir/b c.txt" >/dev/null; [ -z "$(ev)" ]; say "this container only" $?
t; cat "$D/a.txt" >/dev/null; [ -z "$(ev)" ]; say "not a member" $?
set_ "{\"do\":\"set\",\"path\":\"$D\",\"protected\":false,\"entries\":[$E1],\"reset\":false}"
t; u chmod 640 "$D/a.txt"; ev | grep -q "$D/a.txt 0x40000"; say "permissions" $?
t; u python3 -c "import os; os.utime(\"$D/a.txt\",(1,1))"; ev | grep -q "$D/a.txt 0x100"; say "attributes" $?
t; systemctl restart paneless-audit; u python3 -c "import os; f=os.open(\"$D/a.txt\",os.O_PATH if 0 else 0); os.fchmod(f,0o600)"; ev | grep -q "$D/a.txt 0x40000"; say "a call on an open file" $?
t; u mv "$D/a.txt" "$D/c.txt"; O=$(ev); grep -q "$D/a.txt 0x10000" <<<"$O"; say "rename" $?
t; for i in $(seq 1500); do echo > "$D/f$i"; done; S=$(date +%s.%N); python3 -c "import sys; sys.exit(float('$S')-float('$T')>12)"; say "1500 files made without waiting" $?
[ "$(ev | wc -l)" -lt 1600 ]; say "limited" $?
t; echo '<5>audit: test' >/dev/null; systemctl restart paneless-audit; u cat "$D/c.txt" >/dev/null; ev | grep -q "$D/c.txt 0x1"; say "after a restart of the service" $?
N=$(md5sum < /etc/paneless/audit.json)
for j in '{"do":"set","path":"/","protected":false,"entries":['"$E1"'],"reset":false}' '{"do":"set","path":"/var/log","protected":false,"entries":['"$E1"'],"reset":false}' \
  '{"do":"set","path":"/home/../etc","protected":false,"entries":[],"reset":false}' '{"do":"set","path":"relative","protected":false,"entries":[],"reset":false}' \
  '{"do":"set","path":"/home/nothing","protected":false,"entries":['"$E1"'],"reset":false}' "{\"do\":\"set\",\"path\":\"$D\",\"protected\":false,\"entries\":[{\"who\":\"user:nobody-here\",\"type\":1,\"mask\":1,\"scope\":49,\"only\":false}],\"reset\":false}" \
  "{\"do\":\"set\",\"path\":\"$D\",\"protected\":false,\"entries\":[{\"who\":\"Everyone\",\"type\":4,\"mask\":1,\"scope\":49,\"only\":false}],\"reset\":false}" \
  "{\"do\":\"set\",\"path\":\"$D\",\"protected\":1,\"entries\":[],\"reset\":false}" '{"do":"policy","value":7}' '{"do":"policy","value":"3"}' '{"do":"policy","value":true}' '{"do":"shell"}' '[]' 'x' ''; do
  set_ "$j" 2>/dev/null; [ $? = 1 ] && [ "$N" = "$(md5sum < /etc/paneless/audit.json)" ] && [ "$(cat /etc/paneless/audit-policy)" = 3 ]; say "refused: ${j:0:70}" $?; done
set_ '{"do":"policy","value":0}'; systemctl is-active -q paneless-audit; [ $? != 0 ]; say "policy off: the service ends" $?
systemctl is-enabled -q paneless-audit; [ $? != 0 ]; say "and does not come back" $?
python3 - <<'P'; say "the kernel's audit system is as before" $?
import socket,struct,sys
s=socket.socket(16,3,9); s.bind((0,0)); s.send(struct.pack('=IHHII',16,1000,1,1,0)); v=struct.unpack_from('=10I',s.recv(9000),16)
sys.exit(not(v[1]==0 and v[3]==0 and v[5]==64))
P
rm -rf "$D" /etc/paneless/audit.json; echo $P > /etc/paneless/audit-policy; [ -e /tmp/audit.keep ] && mv /tmp/audit.keep /etc/paneless/audit.json; [ -e /etc/paneless/audit.json ] || rm -f /etc/paneless/audit-policy
exit $F
