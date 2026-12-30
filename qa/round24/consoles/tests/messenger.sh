#!/bin/bash
# As root in a test machine where "test" is logged on at the screen: the Messenger service, from this computer, from "another" one (a network namespace) and with bad packets
F=0; say() { if [ "$2" = 0 ]; then echo "PASS $1"; else echo "FAIL $1"; F=1; fi; }
N="/usr/local/lib/paneless/cmd/winnet net"; u() { runuser -u test -- "$@" </dev/null 2>&1; }
systemctl stop paneless-messenger; ! systemctl is-enabled -q paneless-messenger; say "does not start by itself" $?
[ -z "$(ss -Hlntu 'sport = :139 or sport = :138 or sport = :137')" ]; say "nothing listens before it is started" $?
u $N name | grep -q "has not been started"; say "net name says that it does not run" $?
systemctl start paneless-messenger; sleep 1
cat > /tmp/watch.py <<'P'
import socket
s=socket.socket(1); s.connect('/run/paneless-messenger/socket'); s.sendall(b'{"do":"watch"}\n')
while 1:
    d=s.recv(9999)
    if not d: break
    print(d.decode(), end='', flush=True)
P
runuser -u test -- python3 /tmp/watch.py > /tmp/watch.out & W=$!; sleep 1
got() { sleep .7; tail -n 1 /tmp/watch.out | grep -q "$1"; }
u $N send $(hostname) one two; got '"text": "one two"'; say "to this computer" $?
u $N send TEST three; got '"to": "TEST", "text": "three"'; say "to a user" $?
printf 'from samba\n' | timeout 15 smbclient --option='disable netbios=no' --option='client min protocol=NT1' -M $(hostname) -I 127.0.0.1 -p 139 -U anna%x >/dev/null 2>&1; got '"from": "ANNA".*from samba'; say "Samba's own sender (smbclient -M)" $?
u $N send nobody-here x | grep -q "2273"; say "an unknown name" $?
ip netns add other; ip link add mv0 type veth peer name mv1; ip link set mv1 netns other; ip address add 10.77.0.1/24 brd + dev mv0; ip link set mv0 up
ip netns exec other sh -c 'ip address add 10.77.0.2/24 brd + dev mv1; ip link set mv1 up; ip link set lo up'; sleep 2
o() { ip netns exec other unshare -u -m sh -c 'hostname OTHER; mount -t tmpfs none /run/paneless-messenger; exec "$@"' sh "$@" </dev/null 2>&1; }
o $N send $(hostname) found by its name; got '"from": "OTHER", "address": "10.77.0.2", "to": "'"$(hostname | tr a-z A-Z)"'"'; say "from another computer, by computer name (port 137)" $?
o $N send test found by the user; got '"to": "TEST", "text": "found by the user"'; say "from another computer, by user name" $?
o $N send '*' everybody; got '"text": "everybody"'; say "to the workgroup (port 138)" $?
systemctl restart paneless-messenger; kill $W 2>/dev/null; runuser -u test -- python3 /tmp/watch.py > /tmp/watch.out & W=$!; sleep 1.5
cat > /tmp/bad.py <<'P'
import socket,struct,os,sys,random,time
sys.path.append('/usr/lib/paneless'); import w2kmsg as W
A='10.77.0.1'; H=sys.argv[1].upper(); random.seed(4)
def con():
    s=socket.create_connection((A,139),5); s.settimeout(8); return s
def session(to=H):
    s=con(); s.sendall(W.frame(0x81,W.encoded(to)+W.encoded('X'))); return s, W.read(s)[0]
print('name', session('NOTHERE')[1])
s,k=session(); s.sendall(W.frame(0,W.block(0x72))); W.read(s)
for i in range(120):
    try:
        s,k=session(); b=bytearray(W.block(random.choice((0xd0,0xd5,0xd7,0xd6,0x25)),os.urandom(2*random.randrange(4)),os.urandom(random.randrange(200)))); 
        for _ in range(random.randrange(4)): b[random.randrange(len(b))]=random.randrange(256)
        s.sendall(struct.pack('>I',random.choice((len(b),len(b),0x1ffff,3)))+b); s.settimeout(.2); s.recv(99)
    except (OSError,ConnectionError,ValueError): pass
    finally: s.close()
u=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
for i in range(300): u.sendto(os.urandom(random.randrange(300)),(A,random.choice((137,138))))
time.sleep(1)
s,k=session(); t=b'\x1b[31mred\x07\xe2\x80\xae\0'.replace(b'\0',b''); s.sendall(W.frame(0,W.block(0xd0,data=b'\4<b>EVE\n\0\4'+H.encode()+b'\0\1'+struct.pack('<H',len(t))+t))); W.read(s)
print('spam', sum(W.deliver(A,H,'spam %d'%i,'SPAM')==0 for i in range(30)))
P
sleep 1; ip netns exec other python3 /tmp/bad.py $(hostname) > /tmp/bad.out 2>&1; cat /tmp/bad.out
grep -q "name 131" /tmp/bad.out; say "a name that is not here is refused" $?
systemctl is-active -q paneless-messenger && [ "$(systemctl show -P NRestarts paneless-messenger)" = 0 ]; say "120 broken sessions and 300 broken datagrams do no harm" $?
grep -q 'spam [0-9]$' /tmp/bad.out; say "not more than 10 messages a minute from one address" $?
! grep -qP '\x1b|\x07|u001b|u0007|u202e' /tmp/watch.out; say "no control characters come through" $?
systemd-run -q --wait --pipe --uid=lightdm python3 -c "
import socket; s=socket.socket(1); s.connect('/run/paneless-messenger/socket'); s.sendall(b'{\"do\":\"watch\"}\n'); import sys
try: sys.exit(s.recv(9)!=b\"\")
except ConnectionResetError: pass"; say "a system account gets nothing" $?
P=$(systemctl show -P MainPID paneless-messenger); grep -q "CapEff:	0000000000000400" /proc/$P/status && [ "$(stat -c %u /proc/$P)" != 0 ]; say "runs without rights except its port" $?
ufw --force enable >/dev/null 2>&1; systemctl restart paneless-messenger; ufw show added | grep -c Messenger | grep -qx 3; say "its three ports in the firewall" $?
systemctl stop paneless-messenger; ! ufw show added | grep -q Messenger; say "and closed again" $?
ufw --force disable >/dev/null 2>&1
ip link del mv0; ip netns del other; kill $W 2>/dev/null
exit $F
